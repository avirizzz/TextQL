"""Narrow authorization for agent database operations."""
from __future__ import annotations

from app.agent.deps import RunCtx
from app.db.models import TableSchema, ValidationResult

ENTERPRISE_TEMPLATES = {"workforce", "client_ops"}
PROTECTED_TABLES = {
    "critical_action_approvals", "employee_agent_passkeys",
    "sqlite_master", "sqlite_schema",
}


def visible_schema(ctx: RunCtx, *, refresh: bool = False) -> list[TableSchema]:
    return [table for table in ctx.schema(refresh=refresh) if table.name.casefold() not in PROTECTED_TABLES]


def write_tier(ctx: RunCtx, state: dict) -> str | None:
    """managed = enterprise workspace (approval needs a passkey); personal = the user's own sandbox
    (approval + snapshot); both allow DML and DDL. None = read-only (primary DBs, viewers)."""
    ds = ctx.deps.registry.get(ctx.ds_id, ctx.user)
    if ds.kind != "sandbox" or ds.readonly or not ctx.user.can_write:
        return None
    return "managed" if ctx.deps.sandboxes.get(ds.id).template in ENTERPRISE_TEMPLATES else "personal"


def can_prepare_write(ctx: RunCtx, state: dict) -> bool:
    return write_tier(ctx, state) is not None


def validate_operation(check: ValidationResult) -> None:
    """Keep control tables off-limits; the SQL guard bounds the statement and a human approves it."""
    if PROTECTED_TABLES.intersection(t.casefold() for t in check.tables):
        raise ValueError("This operation targets a protected table.")
