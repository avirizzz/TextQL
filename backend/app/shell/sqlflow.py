"""SQL execution flow: reads, write gating (human-in-the-loop) and error hints."""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Any

import sqlglot
from sqlglot import exp

from app.db.introspect import apply_docs
from app.security.pii import guess_pii_columns, mask_rows, redact_text
from app.agent.operation_policy import PROTECTED_TABLES
from app.security.rbac import allowed_tables
from app.shell import approval
from app.shell.render import render_result
from app.tools.sql_exec import execute_write, run_sql
from app.tools.sql_guard import validate_sql

if TYPE_CHECKING:
    from app.shell.session import ShellSession

def hint(msg: str) -> str:
    low = msg.lower()
    if "not allowed" in low or "permission" in low:
        return "your role or table ACL does not cover this table; try .tables"
    if any(w in low for w in ("table", "column", "unknown", "exist")):
        return "check names with .tables and .schema <table>"
    if "statement" in low or "select" in low or "read" in low or "forbidden" in low:
        return "reads must be one SELECT/WITH statement; writes need a sandbox"
    if "timeout" in low or "interrupt" in low:
        return "narrow the query with WHERE/LIMIT or aggregate first"
    return "run 'help' for commands, .schema <table> for columns"


def error_lines(s: ShellSession, msg: str) -> list[str]:
    return [s.st.red(f"ERROR:  {msg}"), s.st.yellow(f"HINT:   {hint(msg)}")]


def is_write_like(sql: str, dialect: str) -> bool:
    try:
        trees = [t for t in sqlglot.parse(sql, read=dialect) if t is not None]
    except Exception:  # noqa: BLE001 - parse errors go through the read path
        return False
    return any(not isinstance(t, (exp.Query, exp.Semicolon)) for t in trees)


async def run_statement(s: ShellSession, sql: str) -> AsyncIterator[str]:
    ds = s.ds
    assert ds is not None
    schema, _ = await asyncio.to_thread(s.registry.schema, ds.id, s.user)
    allowed = allowed_tables(s.user)
    if is_write_like(sql, ds.dialect):
        async for line in _write_gate(s, sql, schema, allowed):
            yield line
        return
    try:
        engine = s.registry.engine(ds.id, s.user)
        res = await asyncio.to_thread(run_sql, engine, sql, schema, max_rows=s.settings.sql_max_rows,
                                      timeout_s=s.settings.sql_timeout_s, allowed_tables=allowed)
    except Exception as exc:  # noqa: BLE001 - shown as a SQL error
        for line in error_lines(s, _msg(exc)):
            yield line
        s.audit("shell.sql", sql=sql, ok=False)
        return
    s.audit("shell.sql", sql=sql, ok=True, rows=res.row_count, ms=res.elapsed_ms)
    if s.settings.pii_masking and s.user.role != "admin":
        docs = s.docs.get(ds.id)
        tagged = {col.name for table in apply_docs(schema, docs.tables) for col in table.columns if col.pii} if docs else set()
        masked = mask_rows(res.columns, res.rows, tagged.union(guess_pii_columns(res.columns)))
        res.rows = [[redact_text(v) if isinstance(v, str) else v for v in row] for row in masked]
    for line in render_result(res, s.st, mode=s.mode, expanded=s.expanded, show_time=s.timer):
        yield line


def _msg(exc: Exception) -> str:
    text = str(exc).strip()
    return text.splitlines()[0][:300] if text else "query failed"


async def propose(s: ShellSession, sql: str) -> AsyncIterator[str]:
    """An agent-drafted change: show it and wait for this terminal's human to confirm it."""
    if s.ds is None:
        return
    schema, _ = await asyncio.to_thread(s.registry.schema, s.ds.id, s.user)
    async for line in _write_gate(s, sql, schema, allowed_tables(s.user)):
        yield line


async def _write_gate(s: ShellSession, sql: str, schema: list, allowed: set[str] | None) -> AsyncIterator[str]:
    ds = s.ds
    assert ds is not None
    check = validate_sql(sql, schema, ds.dialect, allowed, mode="write")
    if PROTECTED_TABLES.intersection(t.casefold() for t in check.tables):
        s.audit("shell.write_refused", sql=sql, reason="protected")
        yield s.st.red("ERROR:  security tables (passkeys, approvals) can't be changed from the terminal.")
        return
    if not check.ok:
        s.audit("shell.write_rejected", sql=sql)
        for line in error_lines(s, "; ".join(check.errors)):
            yield line
        return
    stmts = [t.sql(dialect=ds.dialect) for t in sqlglot.parse(sql, read=ds.dialect) if t is not None]
    if ds.kind != "sandbox":
        s.audit("shell.write_refused", sql=sql, reason="primary")
        yield s.st.red(f"ERROR:  '{ds.id}' is a read-only primary datasource; writes are refused.")
        yield s.st.yellow("HINT:   create a sandbox (copy of this data or a template) from the Sandboxes page, then ssh into it.")
        return
    if not s.user.can_write:
        s.audit("shell.write_refused", sql=sql, reason="role")
        yield s.st.red(f"ERROR:  role '{s.user.role}' is not allowed to write.")
        return
    for line in write_prompt(s, stmts, check.destructive):
        yield line
    if s.agent_mode:
        yield s.st.yellow("NOT EXECUTED: a human must approve writes in the UI (approval dialog) or the terminal.")
        s.audit("shell.write_pending", sql=sql, agent=True)
        return
    s.audit("shell.write_pending", sql=sql)
    yield await approval.request(s, {"kind": "write", "sql": sql, "statements": stmts})


def write_prompt(s: ShellSession, stmts: list[str], destructive: bool) -> list[str]:
    out = [s.st.yellow(f"The following {len(stmts)} statement(s) will modify sandbox '{s.ds.id if s.ds else ''}':")]
    out += [f"  {s.st.cyan(str(i))}. {q}" for i, q in enumerate(stmts, 1)]
    if destructive:
        out.append(s.st.red("WARNING: destructive change (DROP, or DELETE/UPDATE without WHERE)."))
    out.append(s.st.dim("A snapshot is taken first so you can run 'restore <id>'."))
    return out


async def apply_pending(s: ShellSession, answer: str) -> AsyncIterator[str]:
    pending, s.pending = s.pending, None
    if pending is None or s.ds is None:
        return
    answer = answer.strip()
    if "action_id" in pending and answer.lower() == approval.KEY_WORD:
        yield await approval.issue_key(s, pending)
        return
    if not await approval.confirmed(s, pending, answer):
        s.audit("shell.write_cancelled", sql=pending.get("sql", ""))
        yield s.st.yellow("Cancelled. Nothing was changed.")
        return
    ds = s.ds
    try:
        snap = await asyncio.to_thread(s.sandboxes.snapshot, ds.id, "pre-write")
        if pending["kind"] == "restore":
            await asyncio.to_thread(s.sandboxes.restore, ds.id, pending["snapshot_id"])
            s.registry.invalidate(ds.id)
            msg = f"Restored snapshot {pending['snapshot_id']} (current state saved as {snap.id})."
        else:
            schema, _ = s.registry.schema(ds.id, s.user)
            engine = s.registry.engine(ds.id, s.user, write=True)
            res = await asyncio.to_thread(execute_write, engine, pending["sql"], schema,
                                          timeout_s=s.settings.sql_timeout_s)
            s.registry.invalidate(ds.id)
            msg = (f"OK: {res.statements} statement(s), {res.rows_affected} row(s) affected "
                   f"({res.elapsed_ms} ms). Snapshot {snap.id} taken first.")
    except Exception as exc:  # noqa: BLE001
        await approval.finished(s, pending, False)
        s.audit("shell.write_failed", sql=pending.get("sql", ""), error=_msg(exc))
        for line in error_lines(s, _msg(exc)):
            yield line
        return
    await approval.finished(s, pending, True)
    s.audit("shell.write_applied", sql=pending.get("sql", pending.get("snapshot_id", "")), snapshot=snap.id)
    yield s.st.green(msg)


def fmt_audit(detail: dict[str, Any]) -> dict[str, Any]:
    return {k: (v[:500] if isinstance(v, str) else v) for k, v in detail.items()}
