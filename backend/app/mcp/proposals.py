"""Write proposals: MCP drafts, a human approves in the UI. MCP itself can never apply."""
from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

import sqlglot
from sqlalchemy import select, update
from sqlglot import exp

from app.agent.operation_policy import PROTECTED_TABLES
from app.bootstrap import Container
from app.core.types import UserCtx
from app.security.audit import audit
from app.security.rbac import allowed_tables
from app.store.db import session_scope
from app.store.models import McpProposal, utcnow
from app.tools.sql_exec import execute_write
from app.tools.sql_guard import validate_sql

TTL = timedelta(minutes=30)
MAX_PENDING = 20


class ProposalError(ValueError):
    """Safe message for clients."""


def _view(p: McpProposal) -> dict[str, Any]:
    return {"id": p.id, "workspace_id": p.datasource_id, "proposer": p.proposer, "sql": p.sql,
            "reason": p.reason, "statements": p.statements, "destructive": p.destructive,
            "status": p.status, "decided_by": p.decided_by, "result": p.result,
            "created_at": p.created_at.isoformat(), "decided_at": p.decided_at.isoformat() if p.decided_at else None}


def _expire(s) -> None:
    s.execute(update(McpProposal).where(McpProposal.status == "pending",
                                        McpProposal.created_at < utcnow() - TTL).values(status="expired"))


def create(c: Container, proposer: UserCtx, ds_id: str, sql: str, reason: str) -> dict[str, Any]:
    """Validate a draft in write mode and store it as pending. Never executes."""
    ds = c.registry.get(ds_id, proposer)
    if ds.kind != "sandbox":  # the proposer is a viewer, so ds.readonly is always true; the approver is checked later
        raise ProposalError("this workspace is read-only; writes are refused")
    schema, _ = c.registry.schema(ds_id, proposer)
    schema = [t for t in schema if t.name.casefold() not in PROTECTED_TABLES]
    check = validate_sql(sql, schema, ds.dialect, allowed_tables(proposer), mode="write")
    if PROTECTED_TABLES.intersection(t.casefold() for t in check.tables):
        raise ProposalError("security tables cannot be changed")
    if not check.ok:
        raise ProposalError("rejected by the SQL guard: " + "; ".join(check.errors)[:300])
    trees = [t for t in sqlglot.parse(sql, read=ds.dialect) if t is not None]
    if all(isinstance(t, exp.Query) for t in trees):
        raise ProposalError("not a write; use run_query for reads")
    stmts = [t.sql(dialect=ds.dialect) for t in trees]
    with session_scope() as s:
        _expire(s)
        if len(s.scalars(select(McpProposal.id).where(McpProposal.status == "pending")).all()) >= MAX_PENDING:
            raise ProposalError("too many pending proposals; ask a human to review them")
        p = McpProposal(id=str(uuid.uuid4()), proposer=proposer.username, datasource_id=ds_id, sql=sql,
                        reason=reason[:300], statements=stmts, destructive=bool(check.destructive))
        s.add(p)
        audit(s, "mcp.propose_write", user=proposer, target=ds_id, detail={"proposal": p.id, "sql": sql[:500]})
        s.flush()
        return _view(p)


def get(pid: str) -> dict[str, Any] | None:
    with session_scope() as s:
        _expire(s)
        p = s.get(McpProposal, pid)
        return _view(p) if p else None


def list_all(limit: int = 50) -> list[dict[str, Any]]:
    with session_scope() as s:
        _expire(s)
        rows = s.scalars(select(McpProposal).order_by(McpProposal.created_at.desc()).limit(limit)).all()
        return [_view(p) for p in rows]


def reject(pid: str, human: UserCtx) -> dict[str, Any]:
    with session_scope() as s:
        _expire(s)
        n = s.execute(update(McpProposal).where(McpProposal.id == pid, McpProposal.status == "pending")
                      .values(status="rejected", decided_by=human.username, decided_at=utcnow())).rowcount
        if not n:
            raise ProposalError("proposal is not pending")
        audit(s, "mcp.write_rejected", user=human, target=pid)
    return get(pid) or {}


def approve(c: Container, pid: str, human: UserCtx) -> dict[str, Any]:
    """Human approval: claim once, re-validate with the approver's rights, snapshot, then write."""
    with session_scope() as s:
        _expire(s)
        n = s.execute(update(McpProposal).where(McpProposal.id == pid, McpProposal.status == "pending")
                      .values(status="applying", decided_by=human.username, decided_at=utcnow())).rowcount
        p = s.get(McpProposal, pid)
        if not n or p is None:
            raise ProposalError("proposal is not pending")
        ds_id, sql = p.datasource_id, p.sql
    status, msg = "applied", ""
    try:
        ds = c.registry.get(ds_id, human)
        if ds.kind != "sandbox" or ds.readonly:
            raise ProposalError("workspace is read-only")
        schema, _ = c.registry.schema(ds_id, human)
        schema = [t for t in schema if t.name.casefold() not in PROTECTED_TABLES]
        check = validate_sql(sql, schema, ds.dialect, allowed_tables(human), mode="write")
        if not check.ok or PROTECTED_TABLES.intersection(t.casefold() for t in check.tables):
            raise ProposalError("no longer passes the SQL guard")
        snap = c.sandboxes.snapshot(ds_id, "Before approved MCP write")
        res = execute_write(c.registry.engine(ds_id, human, write=True), sql, schema,
                            timeout_s=c.settings.sql_timeout_s)
        c.registry.invalidate(ds_id)
        msg = f"{res.statements} statement(s), {res.rows_affected} row(s) affected. Snapshot {snap.id}."
    except Exception as exc:  # noqa: BLE001
        status, msg = "failed", (str(exc).splitlines() or ["failed"])[0][:300]
    with session_scope() as s:
        s.execute(update(McpProposal).where(McpProposal.id == pid).values(status=status, result=msg))
        audit(s, f"mcp.write_{status}", user=human, target=pid, detail={"sql": sql[:500], "result": msg})
    out = get(pid) or {}
    if status == "failed":
        raise ProposalError(msg)
    return out
