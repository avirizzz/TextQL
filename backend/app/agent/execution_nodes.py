"""Execute one validated workspace operation and publish the result."""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any, TypeVar

from langchain_core.messages import AIMessage
from langgraph.types import interrupt

from app.agent.citations import database_sources, document_sources, write_target
from app.agent.deps import RunCtx, emit, log, run_ctx
from app.agent.operation_policy import validate_operation, visible_schema, write_tier
from app.agent.state import AgentState
from app.db.introspect import apply_docs
from app.db.models import QueryResult
from app.security.pii import guess_pii_columns, mask_rows, redact_text
from app.shell.ansi import Style
from app.shell.render import render_result
from app.tools.chart import make_chart
from app.tools.schema_diff import changes_payload
from app.tools.sql_exec import execute_write, run_sql
from app.tools.sql_guard import validate_sql

T = TypeVar("T")


async def _complete_worker(fn: Callable[[], T]) -> T:
    """A confirmed mutation must finish its transaction and record its outcome even if the browser disconnects."""
    task = asyncio.create_task(asyncio.to_thread(fn))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        await asyncio.shield(task)
        raise


async def prepare_approval(state: AgentState) -> AgentState:
    ctx = run_ctx()
    if state["operation"] == "write" and await asyncio.to_thread(write_tier, ctx, state) == "personal":
        changes = changes_payload(state["sql"], ctx.dialect())
        emit("schema", mode="preview", changes=changes, tables=sorted({c["table"] for c in changes}),
             note="Proposed change. Nothing happens until you approve it.")
        return {"approval": {
            "kind": "approve_write", "channel": state["lane"], "requires_passkey": False, "sql": state["sql"],
            "datasource_id": ctx.ds_id, "validation": state["validation"], "changes": changes,
            "destructive": any(c.get("destructive") for c in changes) or state["validation"].get("destructive", False),
            "statements": [s.strip() for s in state["sql"].split(";") if s.strip()],
            "message": f"Will write to {write_target(ctx, ctx.ds_id)}. Review exactly what will change; "
                       "a snapshot is taken first so you can roll back.",
        }}
    if state["operation"] == "write":
        from app.workspaces.approvals import issue_action

        try:
            action_id = await asyncio.to_thread(
                issue_action, settings=ctx.settings, user=ctx.user, datasource_id=ctx.ds_id,
                thread_id=ctx.thread_id, sql=state["sql"], channel=state["lane"],
            )
        except (ValueError, PermissionError) as exc:
            emit("error", message=str(exc), code="approval_unavailable", recoverable=True)
            return {"status": "failed"}
        changes = changes_payload(state["sql"], ctx.dialect())
        emit("schema", mode="preview", changes=changes, tables=sorted({c["table"] for c in changes}),
             note="These are the exact schema changes this statement will make once approved.")
        approval = {
            "kind": "approve_write", "action_id": action_id, "channel": state["lane"], "requires_passkey": True,
            "changes": changes,
            "sql": state["sql"], "datasource_id": ctx.ds_id, "validation": state["validation"],
            "destructive": state["validation"].get("destructive", False),
            "message": f"Will write to {write_target(ctx, ctx.ds_id)}. Review the exact statement, then use a "
                       "single-use passkey to approve it.",
        }
    else:
        approval = {"kind": "approve_query", "sql": state["sql"], "plan": state.get("plan", {}),
                    "reason": "This query may scan a large part of the workspace. Approve to run it."}
    return {"approval": approval}


def confirm_operation(state: AgentState) -> AgentState:
    decision = interrupt(state["approval"])
    if not isinstance(decision, dict) or decision.get("approved") is not True:
        return {"direct": "Cancelled. No changes were made."}
    edited = decision.get("sql")
    if isinstance(edited, str) and edited.strip() and not state["approval"].get("requires_passkey"):
        return {"sql": edited.strip()}  # personal sandbox: the user's own edit is re-validated before running
    return {}


def _finish(ctx: RunCtx, action_id: str, success: bool) -> None:
    if not action_id:
        return
    try:
        from app.workspaces.approvals import finish_action

        finish_action(settings=ctx.settings, user=ctx.user, action_id=action_id, success=success)
    except Exception as exc:  # noqa: BLE001 - never retry an operation for bookkeeping
        log.error("workspace_approval_outcome_failed", action_id=action_id, error=type(exc).__name__)


def _write(ctx: RunCtx, state: AgentState) -> str:
    action_id = state["approval"].get("action_id", "")
    success = False
    try:
        tier = write_tier(ctx, state)
        if tier is None:
            raise PermissionError("Workspace write access changed before execution.")
        schema = visible_schema(ctx, refresh=True)
        sql = state["sql"]
        allowed = ctx.acl
        check = validate_sql(sql, schema, ctx.dialect(), allowed, ctx.settings.sql_max_rows, mode="write")
        if not check.ok or (tier == "managed" and check.normalized_sql != sql):
            raise ValueError("The reviewed statement no longer matches the current schema.")
        validate_operation(sql, check, schema, tier)
        snapshot = ctx.deps.sandboxes.snapshot(ctx.ds_id, f"Before approved {state['lane']} action")
        engine = ctx.deps.registry.engine(ctx.ds_id, ctx.user, write=True)
        result = execute_write(engine, sql, schema, timeout_s=ctx.settings.sql_timeout_s)
        success = True
        ctx.deps.registry.invalidate(ctx.ds_id)
        _reindex(ctx)
        changes = changes_payload(sql, ctx.dialect())
        emit("schema", mode="applied", changes=changes, tables=sorted({c["table"] for c in changes}),
             note="Applied.")
        rows = f"{result.rows_affected:,} {'row' if result.rows_affected == 1 else 'rows'}"
        return f"Applied the approved change. {rows} affected. Recovery snapshot: `{snapshot.id}`."
    finally:
        _finish(ctx, action_id, success)


def _reindex(ctx: RunCtx) -> None:
    try:
        schemas, fingerprint = ctx.deps.registry.schema(ctx.ds_id, ctx.user, refresh=True)
        ctx.deps.retriever.index_datasource(ctx.ds_id, schemas, ctx.deps.docs.get(ctx.ds_id), fingerprint)
    except Exception as exc:  # noqa: BLE001 - search freshness must not fail an applied change
        log.warning("reindex_failed", error=type(exc).__name__)


def _read(ctx: RunCtx, sql: str) -> QueryResult:
    schema = visible_schema(ctx, refresh=True)
    engine = ctx.deps.registry.engine(ctx.ds_id, ctx.user)
    result = run_sql(engine, sql, schema, timeout_s=ctx.settings.sql_timeout_s,
                     max_rows=ctx.settings.sql_max_rows, allowed_tables={t.name for t in schema})
    if not ctx.settings.pii_masking or ctx.user.role == "admin":
        return result
    docs = ctx.deps.docs.get(ctx.ds_id)
    tagged = {col.name for t in apply_docs(schema, docs.tables) for col in t.columns if col.pii} if docs else set()
    guessed = set(guess_pii_columns(result.columns)) | {"full_name", "home_address"}
    rows = mask_rows(result.columns, result.rows, tagged | guessed)
    result.rows = [[redact_text(value) if isinstance(value, str) else value for value in row] for row in rows]
    return result


def _read_summary(result: QueryResult) -> str:
    if not result.rows:
        return "The query ran successfully. No rows matched the filters."
    if len(result.rows) == len(result.columns) == 1:
        output = result.rows[0][0]
        value = f"{output:,}" if isinstance(output, (float, int)) and not isinstance(output, bool) else str(output)
        return f"**{result.columns[0]}:** {value[:400]}. The query and result are available in the workbench."
    noun = "row" if result.row_count == 1 else "rows"
    cap = " The output reached the row limit." if result.truncated else ""
    return f"The query returned **{result.row_count:,} {noun}**. Explore them in Results.{cap}"


async def execute_operation(state: AgentState) -> AgentState:
    ctx = run_ctx()
    sql = state["sql"]
    ctx.sql = sql
    write = state["operation"] == "write"
    result: QueryResult | None = None
    try:
        if write:
            text = await _complete_worker(lambda: _write(ctx, state))
        else:
            result = await asyncio.to_thread(_read, ctx, sql)
            text = _read_summary(result)
    except Exception as exc:  # noqa: BLE001 - SQL driver errors can expose internals
        log.warning("agent_operation_failed", error=type(exc).__name__, lane=state["lane"])
        message = "The approved change could not be applied." if write else "The database could not run the query."
        emit("error", message=message, code="execution_failed", recoverable=True)
        return {"status": "failed"}
    if result is not None:
        emit("result", **result.model_dump(), sql=sql)
        chart = make_chart(result.columns, result.rows, state["question"])
        if chart.type != "table":
            emit("chart", spec=chart.model_dump())
    if state["lane"] == "terminal":
        output = text if result is None else "\n".join(render_result(result, Style(color=False)))
        emit("shell", command=sql, output=output, ok=True)
    return {"direct": text, **({"proposal": ""} if write else {})}


def _sources(ctx: RunCtx, state: AgentState) -> list[dict[str, Any]]:
    """Citations: tables/databases touched (with location) and uploaded documents used."""
    out: list[dict[str, Any]] = []
    check = state.get("validation") or {}
    if state.get("sql") and check.get("tables"):
        wrote = "Written" if state.get("operation") == "write" else ""
        out += database_sources(ctx, ctx.ds_id, check["tables"], check.get("columns"), wrote)
    if state.get("open_datasource"):
        out += database_sources(ctx, state["open_datasource"], [], written="Created")
    if state.get("attachment_notes"):
        out += document_sources(ctx, state.get("attachments") or [])
    return out


def answer(state: AgentState) -> AgentState:
    if state.get("status") == "failed":
        return {}
    ctx = run_ctx()
    text = state.get("direct") or "Choose a workspace table or describe a database operation."
    data: dict[str, Any] = {"text": text, "run_id": ctx.run_id}
    if state.get("sql"):
        data["sql"] = state["sql"]
    if state.get("operation") == "proposal":
        data["proposal"] = True
    if state.get("open_datasource"):
        data["open_datasource"] = state["open_datasource"]
    sources = _sources(ctx, state)
    if sources:
        data["sources"] = sources
    emit("answer", **data)
    return {"messages": [AIMessage(content=text, additional_kwargs={"run_id": ctx.run_id})],
            "answer": data, "status": "completed"}
