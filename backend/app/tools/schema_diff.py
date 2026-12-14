"""Turns SQL into a precise, UI-ready list of schema changes (pure parsing; nothing is executed)."""
from __future__ import annotations

from typing import Any, Literal

import sqlglot
from pydantic import BaseModel, Field
from sqlglot import exp

Op = Literal["add_table", "drop_table", "rename_table", "add_column", "drop_column", "rename_column",
             "add_index", "add_view", "drop_view", "data"]


class ColumnSpec(BaseModel):
    name: str
    type: str = ""
    primary_key: bool = False
    ref: str | None = None  # "table.column" when the column references another table


class SchemaChange(BaseModel):
    op: Op
    table: str
    column: str | None = None
    new_name: str | None = None
    type: str | None = None
    columns: list[ColumnSpec] = Field(default_factory=list)
    destructive: bool = False
    summary: str = ""


def _name(node: Any) -> str:
    return (node.name if hasattr(node, "name") else str(node)).lower()


def _col_spec(cd: exp.ColumnDef, dialect: str) -> ColumnSpec:
    spec = ColumnSpec(name=_name(cd.this), type=cd.args["kind"].sql(dialect=dialect).lower() if cd.args.get("kind") else "")
    for c in cd.args.get("constraints") or []:
        kind = c.args.get("kind")
        if isinstance(kind, exp.PrimaryKeyColumnConstraint):
            spec.primary_key = True
        elif isinstance(kind, exp.Reference) and isinstance(kind.this, exp.Schema):
            cols = kind.this.expressions
            spec.ref = f"{_name(kind.this.this)}.{_name(cols[0])}" if cols else _name(kind.this.this)
    return spec


def _create(node: exp.Create, dialect: str) -> list[SchemaChange]:
    kind = (node.args.get("kind") or "").upper()
    target = node.this
    if kind == "TABLE" and isinstance(target, exp.Schema):
        cols = [_col_spec(c, dialect) for c in target.expressions if isinstance(c, exp.ColumnDef)]
        name = _name(target.this)
        return [SchemaChange(op="add_table", table=name, columns=cols,
                             summary=f"Create table {name} with {len(cols)} columns")]
    if kind == "TABLE":
        name = _name(target)
        return [SchemaChange(op="add_table", table=name, summary=f"Create table {name} (copy of a query result)")]
    if kind == "INDEX":
        on = _name(target.args.get("table")) if isinstance(target, exp.Index) else ""
        return [SchemaChange(op="add_index", table=on, summary=f"Add an index on {on}")]
    if kind == "VIEW":
        name = _name(target.this if isinstance(target, exp.Schema) else target)
        return [SchemaChange(op="add_view", table=name, summary=f"Create view {name}")]
    return []


def _drop(node: exp.Drop) -> list[SchemaChange]:
    kind = (node.args.get("kind") or "").upper()
    name = _name(node.this)
    if kind == "TABLE":
        return [SchemaChange(op="drop_table", table=name, destructive=True,
                             summary=f"Delete table {name} and all its rows")]
    if kind == "VIEW":
        return [SchemaChange(op="drop_view", table=name, summary=f"Delete view {name}")]
    return []


def _alter(node: exp.Alter, dialect: str) -> list[SchemaChange]:
    table = _name(node.this)
    out: list[SchemaChange] = []
    for act in node.args.get("actions") or []:
        if isinstance(act, exp.ColumnDef):
            spec = _col_spec(act, dialect)
            out.append(SchemaChange(op="add_column", table=table, column=spec.name, type=spec.type,
                                    columns=[spec], summary=f"Add column {spec.name} to {table}"))
        elif isinstance(act, exp.Drop) and (act.args.get("kind") or "").upper() == "COLUMN":
            col = _name(act.args["tables"][0]) if act.args.get("tables") else _name(act.this)
            out.append(SchemaChange(op="drop_column", table=table, column=col, destructive=True,
                                    summary=f"Remove column {col} from {table} (its values are lost)"))
        elif isinstance(act, exp.RenameColumn):
            old, new = _name(act.this), _name(act.args["to"])
            out.append(SchemaChange(op="rename_column", table=table, column=old, new_name=new,
                                    summary=f"Rename column {old} to {new} in {table}"))
        elif isinstance(act, exp.AlterRename):
            new = _name(act.this)
            out.append(SchemaChange(op="rename_table", table=table, new_name=new, summary=f"Rename table {table} to {new}"))
    return out


def schema_changes(sql: str, dialect: str = "sqlite") -> list[SchemaChange]:
    """Parse SQL (possibly several statements) into schema changes; unparseable input yields []."""
    try:
        statements = sqlglot.parse(sql, read=dialect)
    except sqlglot.errors.SqlglotError:
        return []
    out: list[SchemaChange] = []
    for st in statements:
        if st is None:
            continue
        if isinstance(st, exp.Create):
            out += _create(st, dialect)
        elif isinstance(st, exp.Drop):
            out += _drop(st)
        elif isinstance(st, exp.Alter):
            out += _alter(st, dialect)
        elif isinstance(st, (exp.Insert, exp.Update, exp.Delete)):
            table = _name(st.this.this if isinstance(st.this, exp.Schema) else st.this)
            verb = {"Insert": "Add rows to", "Update": "Change rows in", "Delete": "Remove rows from"}[type(st).__name__]
            wide = isinstance(st, (exp.Update, exp.Delete)) and not st.args.get("where")
            out.append(SchemaChange(op="data", table=table, destructive=wide,
                                    summary=f"{verb} {table}" + (" (every row)" if wide else "")))
    return out


def changes_payload(sql: str, dialect: str = "sqlite") -> list[dict[str, Any]]:
    return [c.model_dump(exclude_none=True) for c in schema_changes(sql, dialect)]
