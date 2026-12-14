from __future__ import annotations

import hashlib
import json
import sqlite3
from typing import Any

from sqlalchemy import Connection, Engine, func, inspect, select
from sqlalchemy import table as sql_table

from app.config import get_settings
from app.db.models import ColumnInfo, ForeignKey, QueryResult, TableSchema
from app.db.sqlite_safety import install_guards, set_deadline


def list_tables(engine: Engine) -> list[str]:
    inspector = inspect(engine)
    return sorted(set(inspector.get_table_names()) | set(inspector.get_view_names()))


def _sqlite_schema(conn: Connection, name: str) -> TableSchema:
    db: sqlite3.Connection = conn.connection.driver_connection
    readonly = conn.get_execution_options().get("textql_readonly")

    def metadata(action: int, op: str | None, arg: str | None,
                 database: str | None, source: str | None) -> int:
        if (action == sqlite3.SQLITE_PRAGMA and op in {"table_xinfo", "foreign_key_list"}
                and arg == name and database == "main"):
            return sqlite3.SQLITE_OK
        if action in (sqlite3.SQLITE_READ, sqlite3.SQLITE_SELECT) and database in ("main", None):
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    # Normal guards deny even metadata pragmas with arguments.
    ident = conn.dialect.identifier_preparer.quote_identifier(name)
    if readonly is not None:
        db.set_authorizer(metadata)
    try:
        info = db.execute(f"PRAGMA main.table_xinfo({ident})").fetchall()
        keys = db.execute(f"PRAGMA main.foreign_key_list({ident})").fetchall()
    finally:
        if readonly is not None:
            install_guards(db, allow_writes=not readonly)
    return TableSchema(
        name=name,
        columns=[
            ColumnInfo(name=col, type=kind, nullable=not (required or pk), primary_key=bool(pk))
            for _, col, kind, required, _, pk, hidden in info if hidden != 1
        ],
        foreign_keys=[
            ForeignKey(column=row[3], ref_table=row[2], ref_column=row[4] or "") for row in keys
        ],
    )


def _reflect(conn: Connection, name: str) -> TableSchema:
    inspector = inspect(conn)
    primary = inspector.get_pk_constraint(name)["constrained_columns"]
    return TableSchema(
        name=name,
        columns=[
            ColumnInfo(name=c["name"], type=str(c["type"]), nullable=c["nullable"],
                       primary_key=c["name"] in primary)
            for c in inspector.get_columns(name)
        ],
        foreign_keys=[
            ForeignKey(column=col, ref_table=key["referred_table"], ref_column=ref)
            for key in inspector.get_foreign_keys(name)
            for col, ref in zip(key["constrained_columns"], key["referred_columns"])
        ],
    )


def get_schema(engine: Engine, tables: list[str] | None = None,
               with_row_counts: bool = False) -> list[TableSchema]:
    available = list_tables(engine)
    names = available if tables is None else tables
    if set(names) - set(available):
        raise ValueError("Unknown table")
    reflect = _sqlite_schema if engine.dialect.name == "sqlite" else _reflect
    with engine.connect() as conn:
        schemas = [reflect(conn, name) for name in names]
        if with_row_counts:
            db = conn.connection.driver_connection if conn.dialect.name == "sqlite" else None
            if db is not None:
                set_deadline(db, get_settings().sql_timeout_s)
            try:
                for schema in schemas:
                    schema.row_count = conn.scalar(select(func.count()).select_from(sql_table(schema.name)))
            finally:
                if db is not None:
                    set_deadline(db, None)
    return schemas


def sample_rows(engine: Engine, table: str, n: int = 3) -> QueryResult:
    from app.tools.sql_exec import run_sql

    schema = get_schema(engine, [table])
    ident = engine.dialect.identifier_preparer.quote_identifier(table)
    if type(n) is not int or n < 0:
        raise ValueError("Invalid sample size")
    n = min(n, 1000)
    limit = "" if n else " LIMIT 0"
    return run_sql(engine, f"SELECT * FROM {ident}{limit}", schema, max_rows=max(n, 1))


def schema_fingerprint(schemas: list[TableSchema]) -> str:
    shape = sorted((s.name, [(c.name, c.type) for c in s.columns]) for s in schemas)
    return hashlib.sha256(json.dumps(shape, ensure_ascii=False).encode()).hexdigest()


def apply_docs(schemas: list[TableSchema], docs: dict[str, Any]) -> list[TableSchema]:
    result = [s.model_copy(deep=True) for s in schemas]
    tables = docs.get("tables", docs)
    for schema in result:
        entry = tables.get(schema.name, {})
        schema.description = entry.get("description", schema.description)
        for col in schema.columns:
            info = entry.get("columns", {}).get(col.name, {})
            if isinstance(info, str):
                info = {"description": info}
            col.description = info.get("description", col.description)
            col.pii = info.get("pii", col.pii) or col.name in entry.get("pii_columns", [])
    return result
