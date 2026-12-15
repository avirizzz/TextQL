"""Shared state and guarded helpers for MCP tools (forced read-only viewer identity)."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from mcp.server.mcpserver.exceptions import ToolError

from app.agent.operation_policy import PROTECTED_TABLES
from app.bootstrap import Container
from app.core.types import Datasource, UserCtx
from app.db.introspect import apply_docs
from app.db.models import TableSchema
from app.security.audit import audit
from app.security.auth import to_ctx
from app.security.rbac import allowed_tables
from app.store.db import session_scope
from app.store.repo import get_user_by_username


class McpError(ToolError):
    """Safe, user-facing tool error (never carries driver or path details)."""


@dataclass
class McpContext:
    c: Container
    user: UserCtx
    agent: Any = None  # AgentService, set by the server lifespan

    def ds(self, ds_id: str) -> Datasource:
        try:
            return self.c.registry.get(ds_id, self.user)
        except (KeyError, PermissionError):
            raise McpError("unknown workspace or no access") from None

    def schema(self, ds_id: str) -> list[TableSchema]:
        """ACL-filtered schema with docs and without protected tables."""
        self.ds(ds_id)
        tables, _ = self.c.registry.schema(ds_id, self.user)
        docs = self.c.docs.get(ds_id)
        tables = apply_docs(tables, {"tables": docs.tables}) if docs else tables
        return [t for t in tables if t.name.casefold() not in PROTECTED_TABLES]

    def allowed(self, schema: list[TableSchema]) -> set[str]:
        names = {t.name for t in schema}
        acl = allowed_tables(self.user)
        return names if acl is None else names & acl

    def audit(self, action: str, target: str = "", **detail: Any) -> None:
        with session_scope() as s:
            audit(s, f"mcp.{action}", user=self.user, target=target, detail=detail)

    async def run(self, fn, *args, **kwargs):
        return await asyncio.to_thread(fn, *args, **kwargs)


def load_user(username: str) -> UserCtx:
    """Look the MCP identity up, then cap it at viewer: this server never writes."""
    with session_scope() as s:
        row = get_user_by_username(s, username)
        if row is None or row.disabled:
            raise SystemExit(f"TEXTQL_MCP_USER '{username}' not found or disabled")
        return to_ctx(row).model_copy(update={"role": "viewer"})
