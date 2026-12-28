"""Retrieve schema, draft SQL and prepare safe execution."""
from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Iterable

import sqlglot
from langchain_core.messages import HumanMessage, SystemMessage

from app.agent.deps import RunCtx, emit, run_ctx
from app.agent.grounding import check_literals, documented, examples, value_hints
from app.agent.llm import StructuredOutputError
from app.agent.memory_notes import user_notes
from app.agent.operation_policy import (
    PROTECTED_TABLES, can_prepare_write, validate_operation, visible_schema, write_tier,
)
from app.agent.prompts import operations as prompts
from app.agent.schemas import SqlDraft
from app.agent.state import AgentState
from app.db.models import SqlSafetyError, TableSchema
from app.security.injection import clean_user_text, scan_text, wrap_untrusted
from app.security.rbac import has_perm
from app.tools.datagen import DatagenError, build_insert, engine_sampler
from app.tools.datagen_request import parse_request
from app.tools.sql_exec import explain_sql
from app.tools.sql_guard import validate_sql

READ_ONLY = ("This database is read-only, so I can't change it. To try changes safely, open **Sandboxes**, "
             "clone this database (or start from a template), and ask me again there.")
_APPLY = re.compile(r"\b(apply|go ahead|do it|make (these|those|the|that) changes?|implement)\b", re.I)
_SHAPE = re.compile(r"\b(delete\s+from|update\s+\w+\s+set|insert\s+into|(create|alter|drop)\s+(table|index|view|unique)"
                    r"|select\b.+\bfrom\b|with\s+\w+\s+as\s*\()|;\s*$|^select\s+[\d'(*]", re.I | re.S)
_SQL = re.compile(r"^(SELECT|WITH|INSERT|UPDATE|DELETE|CREATE|DROP|ALTER)\b", re.IGNORECASE)
_NATURAL_TERMINAL = re.compile(r"\b(ssh|terminal)\b", re.IGNORECASE)


INJECTION_REFUSAL = ("I can help with a concrete database task. Rephrase the request without instructions "
                     "to bypass safeguards or disclose secrets.")


def clean_question(raw: str) -> str:
    scan = scan_text(raw)
    if scan.score >= 0.65 and set(scan.flags) - {"tool_request", "destructive_sql"}:
        raise ValueError(INJECTION_REFUSAL)
    text = clean_user_text(raw).strip()
    if not text:
        raise ValueError("Enter a database question.")
    return text


def _explicit_sql(question: str) -> tuple[str, str]:
    lead, separator, rest = question.partition(":")
    request = rest.strip() if separator and lead.casefold() in {"sql", "terminal", "ssh"} else question
    lane = "terminal" if separator and lead.casefold() in {"terminal", "ssh"} else "database"
    forced = separator and lead.casefold() in {"sql", "terminal", "ssh"}
    looks_sql = _SQL.match(request) and (forced or _SHAPE.search(request)) and _parses(request)
    return (request if looks_sql else ""), lane


def looks_like_sql(text: str) -> bool:
    """True for real SQL; False for plain sentences (even ones starting with 'update' or 'create')."""
    return bool(_SQL.match(text) and _SHAPE.search(text) and _parses(text))


def _parses(text: str) -> bool:
    """Real SQL, not a sentence that happens to start with a keyword ("create the database", "update me")."""
    try:
        stmts = [st for st in sqlglot.parse(text, read="sqlite") if st is not None]
    except sqlglot.errors.SqlglotError:
        return False
    return bool(stmts) and not any(isinstance(st, sqlglot.exp.Command) for st in stmts)


def _context_tables(ctx: RunCtx, question: str, schema: list[TableSchema]) -> list[TableSchema]:
    words = set(re.findall(r"[a-z][a-z0-9_]+", question.casefold()))
    indexed = ctx.deps.retriever.search_tables(ctx.ds_id, question, k=20, allowed_tables={t.name for t in schema})
    scores = {hit.table: hit.score for hit in indexed}

    def rank(table: TableSchema) -> tuple[int, float]:
        names = set(re.findall(r"[a-z][a-z0-9]+", table.name.casefold().replace("_", " ")))
        columns = {part for c in table.columns for part in c.name.casefold().split("_")} - {"id", "code", "at"}
        return len(words & names) * 4 + len(words & columns), scores.get(table.name, 0.0)

    ranked = sorted(schema, key=rank, reverse=True)
    return ranked[: min(7, ctx.settings.max_tables)]


def render_schema(tables: Iterable[TableSchema]) -> str:
    """Compact, documented schema: one line per column with type, keys and the business meaning."""
    lines = []
    for table in tables:
        lines.append(f"TABLE {table.name}" + (f" -- {table.description[:160]}" if table.description else ""))
        refs = {fk.column: f"{fk.ref_table}.{fk.ref_column}" for fk in table.foreign_keys
                if fk.ref_table.casefold() not in PROTECTED_TABLES}
        for col in table.columns:
            note = " PRIMARY KEY" if col.primary_key else (f" -> {refs[col.name]}" if col.name in refs else "")
            desc = f" -- {col.description[:140]}" if col.description else ""
            lines.append(f"  {col.name} {col.type}{note}{desc}")
    return "\n".join(lines)


def _profile_data(ctx: RunCtx) -> str:
    access = getattr(ctx.user, "agent_access", None)
    if access is None:
        return ""
    profile = json.dumps({"employee_code": access.employee_code, "profile": access.profile},
                         default=str, ensure_ascii=False)
    return "\n" + wrap_untrusted("employee_profile", profile, 1000)


async def _model_sql(ctx: RunCtx, question: str, tables: list[TableSchema], mode: str,
                     prior_error: str, attempt: int, attached: list[str]) -> SqlDraft:
    if mode == "write":
        instructions = prompts.WRITE_SANDBOX
    else:
        instructions = prompts.TERMINAL if mode == "auto" else prompts.READ
    tables = await asyncio.to_thread(documented, ctx, tables)
    hints = await asyncio.to_thread(value_hints, ctx, tables) if mode != "write" else ""
    content = (f"Dialect: {ctx.dialect()}\n{wrap_untrusted('request', question, 4600)}\n"
               f"{wrap_untrusted('schema', render_schema(tables), 12000)}{hints}"
               f"{await asyncio.to_thread(examples, ctx, question)}{_profile_data(ctx)}"
               f"{await asyncio.to_thread(user_notes, ctx)}")
    if attached:
        content += "\n" + wrap_untrusted("attachments", "\n\n".join(attached), 6000)
    if prior_error:
        content += f"\n{wrap_untrusted('validation_error', prior_error, 400)}"
    return await ctx.llm.structured(
        "generate", SqlDraft, [SystemMessage(content=instructions), HumanMessage(content=content)],
        fallback=attempt >= 3,
    )


def _kind(sql: str, mode: str, schema: list[TableSchema], ctx: RunCtx) -> str:
    if mode != "auto":
        return mode
    inferred = validate_sql(sql, schema, ctx.dialect(), {t.name for t in schema}, ctx.settings.sql_max_rows)
    return "read" if inferred.ok else "write"


def _generated_rows(ctx: RunCtx, question: str, schema: list[TableSchema]) -> str:
    """Dummy-data requests become a deterministic INSERT; it still goes through approval like any write."""
    found = parse_request(question, [t.name for t in schema])
    if not found:
        return ""
    table = next(t for t in schema if t.name == found[0])
    engine = ctx.deps.registry.engine(ctx.ds_id, ctx.user)
    return build_insert(table, found[1], ctx.dialect(), engine_sampler(engine))


async def prepare_operation(state: AgentState) -> AgentState:
    ctx = run_ctx()
    question = state["question"]
    explicit, lane = _explicit_sql(question)
    if not explicit and state["intent"] == "sandbox_write" and state.get("proposal") and _APPLY.search(question):
        explicit = state["proposal"]  # "apply the suggested changes" reuses the previewed DDL verbatim
    terminal = lane == "terminal" or state["intent"] == "shell" or bool(_NATURAL_TERMINAL.search(question))
    lane = "terminal" if terminal else "database"
    if terminal and not has_perm(ctx.user, "terminal"):
        return {"direct": "Your role does not have access to the workspace terminal."}
    if terminal and not state.get("terminal_only"):  # open the SSH panel and connect, visibly
        ds = await asyncio.to_thread(ctx.deps.registry.get, ctx.ds_id, ctx.user)
        emit("shell", command=f"ssh {ctx.user.username}@{ctx.ds_id}", ok=True,
             output=f"Connected to {ds.name} ({ds.dialect}). Commands run as {ctx.user.username}; changes need approval.")
    mode = ("write" if state["intent"] == "sandbox_write" else "auto" if terminal or explicit else "read")
    if mode == "write" and not await asyncio.to_thread(can_prepare_write, ctx, state):
        return {"direct": READ_ONLY}
    schema = await asyncio.to_thread(visible_schema, ctx)
    if not schema:
        return {"direct": "There are no tables available to your account in this workspace."}
    if not explicit and state["intent"] == "sandbox_write":
        try:
            explicit = await asyncio.to_thread(_generated_rows, ctx, question, schema)
        except DatagenError as exc:
            return {"direct": str(exc)}
    tables = await asyncio.to_thread(_context_tables, ctx, question, schema)
    emit("tables", tables=[t.name for t in tables], columns={t.name: [c.name for c in t.columns] for t in tables})
    if not explicit and not ctx.llm.available:
        emit("error", message="AI is unavailable. You can use a reviewed SQL statement with the sql: prefix.",
             code="llm_unavailable", recoverable=True, tables=[t.name for t in tables])
        return {"status": "failed"}
    last_error = ""
    for attempt in range(1, 1 + (1 if explicit else min(3, ctx.settings.max_retries))):
        try:
            draft = SqlDraft(sql=explicit) if explicit else await _model_sql(
                ctx, question, tables, mode, last_error, attempt, state.get("attachment_notes") or [],
            )
            sql = draft.sql.strip()
            if not sql:
                return {"direct": "The workspace terminal supports database SQL. Choose a specific database task."}
            kind = _kind(sql, mode, schema, ctx)
            if kind == "write" and not await asyncio.to_thread(can_prepare_write, ctx, state):
                return {"direct": READ_ONLY}
            tier = await asyncio.to_thread(write_tier, ctx, state) if kind == "write" else None
            # own sandbox: new tables may be created, so only the user's ACL limits names
            allowed = ctx.acl if tier else {t.name for t in schema}
            check = validate_sql(sql, schema, ctx.dialect(), allowed, ctx.settings.sql_max_rows, mode=kind)
            shown_sql = check.normalized_sql or sql
            emit("sql", sql=shown_sql, attempt=attempt, dialect=ctx.dialect(), plan=draft.plan[:6])
            emit("validation", **check.model_dump(), attempt=attempt)
            if not check.ok or not check.normalized_sql:
                raise ValueError("; ".join(check.errors) or "The statement did not pass deterministic validation.")
            if kind == "read" and not explicit:
                wrong = await asyncio.to_thread(check_literals, ctx, shown_sql, schema)
                if wrong:  # values that don't exist return empty results silently: fix and retry
                    emit("validation", ok=False, errors=wrong, attempt=attempt)
                    raise ValueError("; ".join(wrong))
            if kind == "write":
                validate_operation(check)
                if state.get("terminal_only"):  # the terminal asks its own human to confirm and applies it
                    return {"direct": "Proposed change. Confirm it in the terminal to apply.", "sql": shown_sql,
                            "operation": "proposal", "lane": lane, "validation": check.model_dump()}
                return {"sql": shown_sql, "operation": kind, "lane": lane, "validation": check.model_dump()}
            engine = await asyncio.to_thread(ctx.deps.registry.engine, ctx.ds_id, ctx.user)
            plan = await asyncio.to_thread(explain_sql, engine, shown_sql, ctx.settings.approval_row_threshold)
            return {"sql": shown_sql, "operation": kind, "lane": lane, "plan": plan.model_dump(),
                    "validation": check.model_dump()}
        except (ValueError, StructuredOutputError, SqlSafetyError) as exc:
            last_error = clean_user_text(str(exc), 300)
            ctx.retries = attempt - 1
        except Exception:  # noqa: BLE001 - driver exceptions can contain SQL or configuration
            last_error = "The database could not plan this statement."
            ctx.retries = attempt - 1
    emit("error", message=last_error or "The statement could not be prepared safely.", code="sql_validation",
         recoverable=True)
    return {"status": "failed"}
