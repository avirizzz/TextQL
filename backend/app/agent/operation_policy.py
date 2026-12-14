"""Narrow authorization for agent database operations."""
from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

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
    """managed = enterprise workspace (one-row changes + passkey); personal = the user's own sandbox
    (DML + DDL, human approval + snapshot); None = read-only (primary DBs, viewers, terminal-only runs)."""
    ds = ctx.deps.registry.get(ctx.ds_id, ctx.user)
    if state.get("terminal_only") or ds.kind != "sandbox" or ds.readonly or not ctx.user.can_write:
        return None
    return "managed" if ctx.deps.sandboxes.get(ds.id).template in ENTERPRISE_TEMPLATES else "personal"


def can_prepare_write(ctx: RunCtx, state: dict) -> bool:
    return write_tier(ctx, state) is not None


def _literal_key(tree: exp.Update | exp.Delete, key: str) -> bool:
    where = tree.args.get("where")
    if not isinstance(where, exp.Where):
        return False
    terms = [where.this]
    while terms:
        term = terms.pop()
        if isinstance(term, exp.Paren):
            terms.append(term.this)
        elif isinstance(term, exp.And):
            terms.extend((term.left, term.right))
        elif not isinstance(term, exp.EQ):
            continue
        else:
            for column, value in ((term.left, term.right), (term.right, term.left)):
                if isinstance(column, exp.Column) and column.name.casefold() == key and isinstance(value, exp.Literal):
                    return True
    return False


def validate_operation(sql: str, check: ValidationResult, schema: list[TableSchema], tier: str = "managed") -> None:
    """Reject broad writes and control-table access even if SQL would otherwise be valid."""
    if PROTECTED_TABLES.intersection(t.casefold() for t in check.tables):
        raise ValueError("This operation targets a protected table.")
    if tier == "personal":  # own sandbox: the guard already allows only safe DML/DDL; a human approves it
        return
    try:
        trees = [tree for tree in sqlglot.parse(sql, read="sqlite") if tree is not None]
    except SqlglotError:
        raise ValueError("The proposed change could not be safely parsed.") from None
    if len(trees) != 1 or not isinstance(trees[0], (exp.Insert, exp.Update, exp.Delete)):
        raise ValueError("Propose a single INSERT, UPDATE, or DELETE.")
    tree = trees[0]
    target = tree.this.this if isinstance(tree.this, exp.Schema) else tree.this
    if not isinstance(target, exp.Table) or target.db or target.catalog:
        raise ValueError("The operation must target one table in the active workspace.")
    table = next((t for t in schema if t.name.casefold() == target.name.casefold()), None)
    if table is None:
        raise ValueError("The operation must target a table you can access.")
    if isinstance(tree, exp.Insert):
        values = tree.expression
        if (not isinstance(values, exp.Values) or len(values.expressions) != 1
                or tree.args.get("conflict") or tree.args.get("alternative")):
            raise ValueError("Only one INSERT VALUES row without replacement is allowed.")
        return
    keys = [column.name.casefold() for column in table.columns if column.primary_key]
    if len(keys) != 1 or not _literal_key(tree, keys[0]) or tree.args.get("from_") or tree.args.get("using"):
        raise ValueError("Use the exact primary key of one row in the WHERE clause.")
