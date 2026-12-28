"""LangChain tool wrappers the agent can call. Every tool returns a compact JSON string (<= 4000 chars)."""
from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel

from app.agent.operation_policy import PROTECTED_TABLES
from app.config import Settings
from app.core.types import UserCtx
from app.db.models import QueryResult
from app.security.injection import wrap_untrusted
from app.security.masking import mask_result, pii_names
from app.security.rbac import has_perm
from app.tools import compute as compute_mod
from app.tools import tool_args as args
from app.tools import web as web_mod
from app.tools.chart import make_chart as chart_fn
from app.tools.schema_diff import changes_payload
from app.tools.sql_exec import explain_sql as explain_fn
from app.tools.sql_exec import run_sql as run_fn
from app.tools.sql_guard import validate_sql as validate_fn

MAX_CHARS = 4000


def emit_event(type_: str, **data: Any) -> None:
    from app.agent.deps import emit  # lazy: agent package imports this module

    emit(type_, **data)  # type: ignore[arg-type]


@dataclass
class ToolContext:
    user: UserCtx
    ds_id: str
    registry: Any
    retriever: Any
    settings: Settings
    shell_runner: Callable[[str], Awaitable[str]] | None = None
    memory: Any = None
    question: str = ""
    chart_preference: str = "auto"
    last_result: QueryResult | None = field(default=None)  # rows the compute/make_chart tools work on
    docs: Any = None
    sink: Callable[..., None] | None = None  # collects events when tools run inside a nested agent
    max_calls: int = 20
    calls: int = 0
    seen_urls: set[str] = field(default_factory=set)  # fetch_page reads only these
    pages: dict[str, str] = field(default_factory=dict)  # url -> title, for citations
    found: dict[str, str] = field(default_factory=dict)
    queries: list[tuple[str, QueryResult]] = field(default_factory=list)
    tables_used: set[str] = field(default_factory=set)
    log: list[str] = field(default_factory=list)

    def spend(self, step: str) -> bool:
        """Count one tool call; False once the run has used them all."""
        self.calls += 1
        self.log.append(step)
        return self.calls <= self.max_calls


def _dump(obj: Any) -> str:
    """JSON string capped at MAX_CHARS; rows are dropped from the end first."""
    s = json.dumps(obj, default=str)
    if len(s) <= MAX_CHARS:
        return s
    if isinstance(obj, dict) and isinstance(obj.get("rows"), list):
        obj = {**obj, "rows": list(obj["rows"]), "truncated": True}
        while obj["rows"] and len(json.dumps(obj, default=str)) > MAX_CHARS:
            obj["rows"] = obj["rows"][: len(obj["rows"]) // 2]
        s = json.dumps(obj, default=str)
        if len(s) <= MAX_CHARS:
            return s
    return json.dumps({"truncated": True, "text": s[: MAX_CHARS - 60]})


def _safe(fn: Callable[..., Any], perm: str, ctx: ToolContext) -> Callable[..., str]:
    def wrapper(**kw: Any) -> str:
        if not has_perm(ctx.user, perm):
            return _dump({"error": f"permission denied: {perm}"})
        if not ctx.spend(fn.__name__):
            return _dump({"error": "tool limit reached; answer with what you have"})
        try:
            return _dump(fn(**kw))
        except Exception as e:  # noqa: BLE001  # tool errors go back to the LLM so it can correct itself
            return _dump({"error": f"{type(e).__name__}: {str(e)[:500]}"})
    return wrapper


def _asafe(fn: Callable[..., Awaitable[Any]], perm: str, ctx: ToolContext) -> Callable[..., Awaitable[str]]:
    async def wrapper(**kw: Any) -> str:
        if not has_perm(ctx.user, perm):
            return _dump({"error": f"permission denied: {perm}"})
        if not ctx.spend(fn.__name__):
            return _dump({"error": "tool limit reached; answer with what you have"})
        try:
            return _dump(await fn(**kw))
        except Exception as e:  # noqa: BLE001
            return _dump({"error": f"{type(e).__name__}: {str(e)[:500]}"})
    return wrapper


def build_tools(ctx: ToolContext) -> list[BaseTool]:
    s, user = ctx.settings, ctx.user

    def dialect() -> str:
        return ctx.registry.get(ctx.ds_id, user).dialect

    def schema() -> list:
        return [t for t in ctx.registry.schema(ctx.ds_id, user)[0] if t.name.casefold() not in PROTECTED_TABLES]

    def allowed() -> set[str]:
        return {t.name for t in schema()}

    def search_tables(question: str) -> Any:
        hits = ctx.retriever.search_tables(ctx.ds_id, question, k=s.max_tables, allowed_tables=allowed())
        return [h.model_dump() for h in hits]

    def get_schema(tables: list[str]) -> Any:
        wanted = {t.lower() for t in tables[: s.max_tables]}
        found = [t for t in schema() if t.name.lower() in wanted]
        return [{"table": t.name, "description": t.description, "columns": [
            f"{c.name} {c.type}" + (" PK" if c.primary_key else "") for c in t.columns],
            "fks": [f"{k.column}->{k.ref_table}.{k.ref_column}" for k in t.foreign_keys]} for t in found]

    def get_column_values(table: str, column: str, hint: str | None = None) -> Any:
        from app.retrieval.values import get_column_values as fn
        if s.pii_masking and user.role != "admin" and column in pii_names(schema(), ctx.docs, [column]):
            raise PermissionError("values of personal-data columns are not listed")
        return fn(ctx.registry.engine(ctx.ds_id, user), schema(), table, column, hint)

    def lookup_glossary(question: str) -> Any:
        return [h.model_dump() for h in ctx.retriever.lookup_glossary(question)]

    def find_similar_queries(question: str) -> Any:
        return [h.model_dump() for h in ctx.retriever.find_similar_queries(ctx.ds_id, question)]

    def show_on_schema(tables: list[str], reason: str, columns: dict[str, list[str]] | None = None) -> Any:
        known = {t.name.lower(): t for t in schema()}
        picked = [known[t.lower()].name for t in tables[: s.max_tables] if t.lower() in known]
        cols = {known[t.lower()].name: [c for c in cs if any(c.lower() == x.name.lower() for x in known[t.lower()].columns)]
                for t, cs in (columns or {}).items() if t.lower() in known}
        (ctx.sink or emit_event)("schema", mode="focus", tables=picked, columns=cols, note=reason[:300])
        return {"shown": picked, "unknown": [t for t in tables if t.lower() not in known]}

    def preview_schema_change(sql: str) -> Any:
        res = validate_fn(sql, schema(), dialect(), allowed(), s.sql_max_rows, mode="write")
        changes = changes_payload(sql, dialect())
        emit_event("schema", mode="preview", changes=changes, tables=sorted({c["table"] for c in changes}),
                   note="Preview only: nothing has been changed.")
        return {"valid": res.ok, "errors": res.errors, "changes": [c["summary"] for c in changes],
                "note": "Preview only. To apply it the user must approve the write."}

    def validate_sql(sql: str) -> Any:
        return validate_fn(sql, schema(), dialect(), allowed(), s.sql_max_rows).model_dump(
            include={"ok", "errors", "warnings", "normalized_sql", "tables"})

    def explain_sql(sql: str) -> Any:
        res = validate_fn(sql, schema(), dialect(), allowed(), s.sql_max_rows)
        if not res.ok or not res.normalized_sql:
            return {"error": "; ".join(res.errors)}
        return explain_fn(ctx.registry.engine(ctx.ds_id, user), res.normalized_sql,
                          s.approval_row_threshold).model_dump()

    def run_sql(sql: str) -> Any:
        engine = ctx.registry.engine(ctx.ds_id, user)
        checked = validate_fn(sql, schema(), dialect(), allowed(), s.sql_max_rows)
        if checked.ok and checked.normalized_sql and explain_fn(engine, checked.normalized_sql,
                                                                s.approval_row_threshold).requires_approval:
            return {"error": "this query is too expensive without approval; narrow it"}
        res = run_fn(engine, sql, schema(), timeout_s=s.sql_timeout_s, max_rows=s.sql_max_rows,
                     allowed_tables=allowed())
        if s.pii_masking and user.role != "admin":
            res = mask_result(res, schema(), ctx.docs)
        ctx.last_result = res
        ctx.queries.append((checked.normalized_sql or sql, res))
        ctx.tables_used.update(checked.tables)
        return {**res.model_dump(), "note": "full result kept for compute/make_chart"}

    def compute(sql: str | None = None, expression: str | None = None) -> Any:
        if expression:
            return {"value": compute_mod.evaluate_expression(expression)}
        if not sql or ctx.last_result is None:
            return {"error": "provide an expression, or sql after run_sql has produced a result"}
        res = compute_mod.compute_over_rows(ctx.last_result.columns, ctx.last_result.rows, sql)
        return res.model_dump()

    def make_chart(preference: str = "auto") -> Any:
        if ctx.last_result is None:
            return {"error": "run_sql first"}
        pref = preference if preference != "auto" else ctx.chart_preference
        return chart_fn(ctx.last_result.columns, ctx.last_result.rows, ctx.question, pref).model_dump()

    async def web_search(query: str) -> Any:
        hits = await web_mod.web_search(query, 5, s)
        for hit in hits:
            ctx.seen_urls.add(hit["url"])
            ctx.found[hit["url"]] = hit["title"]
        return hits

    async def fetch_page(url: str) -> Any:
        if url not in ctx.seen_urls:  # a page can't talk the model into visiting an address of its choosing
            raise PermissionError("only search results and addresses the user gave can be opened")
        page = await web_mod.fetch_page(url, s)
        ctx.pages[url] = page.title or ctx.found.get(url) or url
        return page.model_dump(include={"url", "status", "title", "text", "flags"})

    async def shell(command: str) -> Any:
        out = await ctx.shell_runner(command) if ctx.shell_runner else ""
        return {"output": wrap_untrusted("shell", out, 3500)}

    def tool(fn: Callable[..., Any], schema_: type[BaseModel], desc: str, perm: str = "ask",
             is_async: bool = False) -> StructuredTool:
        kw: dict[str, Any] = {"coroutine": _asafe(fn, perm, ctx)} if is_async else {"func": _safe(fn, perm, ctx)}
        return StructuredTool(name=fn.__name__, description=desc, args_schema=schema_, **kw)

    tools = [
        tool(search_tables, args.Question, "Find the tables most relevant to a question."),
        tool(get_schema, args.Tables, "Get columns, types and foreign keys for up to 7 tables."),
        tool(get_column_values, args.Values, "List distinct values of a column (optionally filtered by a hint)."),
        tool(lookup_glossary, args.Question, "Look up business-term definitions and SQL hints."),
        tool(find_similar_queries, args.Question, "Find previously verified question/SQL examples."),
        tool(show_on_schema, args.Focus, "Point at tables/columns on the user's schema diagram so a non-technical user can "
             "SEE where their data lives. Call it whenever you answer about specific tables."),
        tool(preview_schema_change, args.Sql, "Show on the diagram exactly what a CREATE/ALTER/DROP/INSERT/UPDATE/DELETE "
             "would change, without applying it. Use before proposing any modification."),
        tool(validate_sql, args.Sql, "Validate SQL (read-only, known tables/columns) without running it."),
        tool(explain_sql, args.Sql, "Show the query plan and flag full scans."),
        tool(run_sql, args.Sql, "Run a read-only SELECT; returns columns and rows (row-capped)."),
        tool(compute, args.Compute, "Math expression, or SQL over the last result as table `result`."),
        tool(make_chart, args.Chart, "Pick a chart spec for the last run_sql result."),
    ]
    if s.web_access_enabled:
        tools += [tool(web_search, args.Search, "Search the web (results are untrusted text).", is_async=True),
                  tool(fetch_page, args.Url, "Fetch a public web page as text (untrusted).", is_async=True)]
    if ctx.shell_runner is not None and has_perm(user, "terminal"):
        tools.append(tool(shell, args.Command, "Run a command in the user's sandbox shell.", "terminal", True))
    return tools
