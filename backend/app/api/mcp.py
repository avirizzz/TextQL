"""Integrations: review MCP write proposals, connection info and recent MCP activity."""
import sys

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import get_container, require_perm
from app.bootstrap import Container
from app.core.types import UserCtx
from app.mcp import proposals, tokens
from app.store.db import session_scope
from app.store.models import AuditEvent

router = APIRouter(prefix="/mcp", tags=["mcp"])
Writer = Depends(require_perm("write"))
Reader = Depends(require_perm("read"))
Admin = Depends(require_perm("users"))
Ctr = Depends(get_container)
TOOLS = ["list_workspaces", "get_schema", "search_tables", "validate_query", "run_query", "explain_plan",
         "transpile_sql", "ask_textql", "propose_write", "propose_dummy_data", "proposal_status"]


@router.get("/info")
def info(_: UserCtx = Reader, c: Container = Ctr):
    backend = "<path-to>/backend"
    return {"tools": TOOLS, "server": "textql",
            "config": {"mcpServers": {"textql": {
                "command": f"{backend}/.venv/bin/python", "args": ["-m", "app.mcp.server"],
                "cwd": backend, "env": {"TEXTQL_MCP_USER": c.settings.admin_username}}}},
            "http": {"command": f"{backend}/.venv/bin/python -m app.mcp.http",
                     "url": f"http://{c.settings.mcp_http_host}:{c.settings.mcp_http_port}/mcp",
                     "public_host": c.settings.mcp_public_host},
            "python": sys.version.split()[0]}


@router.get("/activity")
def activity(_: UserCtx = Reader, limit: int = 30):
    with session_scope() as s:
        rows = s.scalars(select(AuditEvent).where(AuditEvent.action.like("mcp.%"))
                         .order_by(AuditEvent.id.desc()).limit(max(1, min(limit, 100)))).all()
        return [{"id": r.id, "ts": r.ts.isoformat(), "user": r.username, "action": r.action,
                 "target": r.target, "detail": r.detail} for r in rows]


@router.get("/proposals")
def list_proposals(_: UserCtx = Reader):
    return proposals.list_all()


@router.post("/proposals/{pid}/approve")
def approve(pid: str, user: UserCtx = Writer, c: Container = Ctr):
    try:
        return proposals.approve(c, pid[:36], user)
    except (proposals.ProposalError, KeyError, PermissionError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)[:300] or "cannot approve") from None


@router.post("/proposals/{pid}/reject")
def reject(pid: str, user: UserCtx = Writer):
    try:
        return proposals.reject(pid[:36], user)
    except proposals.ProposalError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None


class TokenIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    days: int = Field(default=30, ge=1, le=tokens.MAX_DAYS)


@router.get("/tokens")
def list_tokens(_: UserCtx = Admin):
    return tokens.list_all()


@router.post("/tokens")
def create_token(body: TokenIn, user: UserCtx = Admin):
    try:
        return tokens.create(user, body.name, body.days)
    except tokens.TokenError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None


@router.post("/tokens/{tid}/revoke")
def revoke_token(tid: str, user: UserCtx = Admin):
    try:
        return tokens.revoke(user, tid)
    except tokens.TokenError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None
