from __future__ import annotations

import math
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, time
from decimal import Decimal
from time import monotonic
from typing import Any

from sqlalchemy import Connection, Engine
from sqlalchemy.exc import DBAPIError
from sqlglot import Dialect, exp

from app.config import get_settings
from app.db.introspect import get_schema
from app.db.models import PlanResult, QueryResult, SqlSafetyError, TableSchema, WriteResult
from app.db.sqlite_safety import _authorizer, install_guards, set_deadline
from app.tools.sql_guard import _parse, _render, validate_sql


@contextmanager
def _deadline(conn: Connection, timeout_s: float) -> Iterator[None]:
    if not math.isfinite(timeout_s) or timeout_s <= 0:
        raise ValueError("SQL timeout must be positive and finite")
    dialect = conn.dialect.name
    db = conn.connection.driver_connection
    if dialect == "sqlite":
        set_deadline(db, timeout_s)
    else:
        timeout_ms = max(1, int(min(timeout_s, 2_147_483.647) * 1000))
        if dialect == "postgresql":
            conn.exec_driver_sql(f"SET LOCAL statement_timeout = {timeout_ms}")
        elif dialect == "mysql":
            conn.exec_driver_sql(f"SET SESSION max_execution_time = {timeout_ms}")
    expires = monotonic() + timeout_s
    try:
        yield
        if monotonic() > expires:
            raise TimeoutError("SQL execution timed out")
    except DBAPIError as exc:
        original = exc.orig
        if (getattr(original, "sqlite_errorcode", None) == sqlite3.SQLITE_INTERRUPT
                or getattr(original, "sqlstate", None) == "57014"
                or (dialect == "mysql" and original.args and original.args[0] == 3024)):
            raise TimeoutError("SQL execution timed out") from exc
        raise
    finally:
        if dialect == "sqlite":
            set_deadline(db, None)


@contextmanager
def _sqlite_reads(conn: Connection, allowed: set[str] | None) -> Iterator[None]:
    readonly = conn.get_execution_options().get("textql_readonly")
    if conn.dialect.name != "sqlite" or readonly is None or (readonly and allowed is None):
        yield
        return
    db: sqlite3.Connection = conn.connection.driver_connection
    base = _authorizer(False)
    denied = False

    def authorize(action: int, name: str | None, detail: str | None,
                  database: str | None, source: str | None) -> int:
        nonlocal denied
        if action == sqlite3.SQLITE_READ and (database not in ("main", None) or
                                             (allowed is not None and name not in allowed)):
            denied = True
            return sqlite3.SQLITE_DENY
        return base(action, name, detail, database, source)

    db.set_authorizer(authorize)
    try:
        yield
    except DBAPIError as exc:
        if denied:
            raise SqlSafetyError("Query reads a table outside the allowed scope") from exc
        raise
    finally:
        install_guards(db, allow_writes=not readonly)


def _dialect(engine: Engine) -> str:
    name = engine.dialect.name
    return "postgres" if name == "postgresql" else name


def _json_value(value: Any) -> Any:
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).hex()
    if isinstance(value, (date, time)):
        return value.isoformat()
    if isinstance(value, Decimal):
        value = float(value)
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    return str(value)


def _read_sql(engine: Engine, sql: str, schema: list[TableSchema],
              allowed_tables: set[str] | None, max_rows: int) -> str:
    result = validate_sql(sql, schema, _dialect(engine), allowed_tables, max_rows)
    if not result.ok or result.normalized_sql is None:
        raise SqlSafetyError("; ".join(result.errors))
    return result.normalized_sql


def run_sql(engine: Engine, sql: str, schema: list[TableSchema], *, timeout_s: float = 10,
            max_rows: int = 1000, allowed_tables: set[str] | None = None) -> QueryResult:
    if type(max_rows) is not int or not 0 < max_rows < 2**63 - 1:
        raise SqlSafetyError("Invalid row cap")
    # Fetch one extra row to detect truncation.
    query = _read_sql(engine, sql, schema, allowed_tables, max_rows + 1)
    started = monotonic()
    with (
        engine.connect() as conn,
        _deadline(conn, timeout_s),
        _sqlite_reads(conn, allowed_tables),
        conn.exec_driver_sql(query, execution_options={"no_parameters": True}) as result,
    ):
        columns = list(result.keys())
        rows = result.fetchmany(max_rows + 1)
    return QueryResult(columns=columns, rows=[[_json_value(cell) for cell in row] for row in rows[:max_rows]],
                       row_count=min(len(rows), max_rows), truncated=len(rows) > max_rows,
                       elapsed_ms=int((monotonic() - started) * 1000))


def _sqlite_plan(conn: Connection, query: str, names: set[str], threshold: int) -> PlanResult:
    steps = [row[3] for row in conn.exec_driver_sql(f"EXPLAIN QUERY PLAN {query}")]
    dialect = Dialect.get_or_raise("sqlite")
    known = {dialect.normalize_identifier(exp.to_identifier(name)).name: name for name in names}
    aliases = {key: {name} for key, name in known.items()}
    for table in _parse(query, "sqlite")[0].find_all(exp.Table):
        key = dialect.normalize_identifier(table.this.copy()).name
        if key in known:
            alias = dialect.normalize_identifier(exp.to_identifier(table.alias_or_name)).name
            aliases.setdefault(alias, set()).add(known[key])
    scans: set[str] = set()
    for step in steps:
        if step.startswith("SCAN "):
            label = dialect.normalize_identifier(exp.to_identifier(step[5:])).name
            matches = (alias for alias in aliases if label == alias or label.startswith(alias + " "))
            match = max(matches, key=len, default="")
            scans.update(aliases.get(match, ()))
    scanned = 0
    for name in sorted(scans):
        ident = conn.dialect.identifier_preparer.quote_identifier(name)
        remaining = threshold - scanned + 1
        scanned += conn.exec_driver_sql(
            f"SELECT count(*) FROM (SELECT 1 FROM {ident} LIMIT ?)", (remaining,)
        ).scalar_one()
        if scanned > threshold:
            break
    return PlanResult(steps=steps, full_scans=sorted(scans), est_rows_scanned=scanned,
                      requires_approval=scanned > threshold)


def _server_plan(conn: Connection, query: str, threshold: int) -> PlanResult:
    if conn.dialect.name == "postgresql":
        payload = conn.exec_driver_sql(
            f"EXPLAIN (FORMAT JSON) {query}", execution_options={"no_parameters": True}
        ).scalar_one()
        scans, steps, estimate = [], [], 0
        nodes = [payload[0]["Plan"]]
        while nodes:
            node = nodes.pop()
            kind = node["Node Type"]
            relation = node.get("Relation Name")
            rows = node.get("Plan Rows", 0)
            steps.append(f"{kind}: {relation} ({rows} rows)" if relation else f"{kind} ({rows} rows)")
            if relation:
                estimate += rows
                if kind == "Seq Scan":
                    scans.append(relation)
            nodes.extend(reversed(node.get("Plans", [])))
    else:
        with conn.exec_driver_sql(f"EXPLAIN {query}", execution_options={"no_parameters": True}) as result:
            records = list(result.mappings())
        steps = [f"{row['type']}: {row['table']} ({row['rows']} rows)" for row in records]
        scans = [row["table"] for row in records if row["type"] == "ALL" and row["table"]]
        estimate = sum(int(row["rows"] or 0) for row in records)
    return PlanResult(steps=steps, full_scans=sorted(set(scans)), est_rows_scanned=estimate,
                      requires_approval=estimate > threshold)


def explain_sql(engine: Engine, sql: str, approval_row_threshold: int = 400_000) -> PlanResult:
    if type(approval_row_threshold) is not int or not 0 <= approval_row_threshold < 2**63 - 1:
        raise ValueError("Invalid approval threshold")
    schema = get_schema(engine)
    query = _read_sql(engine, sql, schema, None, get_settings().sql_max_rows)
    with engine.connect() as conn, _deadline(conn, get_settings().sql_timeout_s), _sqlite_reads(conn, None):
        if engine.dialect.name == "sqlite":
            return _sqlite_plan(conn, query, {table.name for table in schema}, approval_row_threshold)
        return _server_plan(conn, query, approval_row_threshold)


def _run_statements(conn: Connection, statements: list[str]) -> int:
    affected = 0
    for statement in statements:
        with conn.exec_driver_sql(statement.replace("%", "%%")) as cursor:
            if cursor.returns_rows:
                while cursor.fetchmany(256):
                    pass
            elif cursor.rowcount and cursor.rowcount > 0:
                affected += cursor.rowcount
    return affected


def execute_write(engine: Engine, sql: str, schema: list[TableSchema], *, timeout_s: float = 10) -> WriteResult:
    dialect = engine.dialect.name
    if dialect not in {"sqlite", "mysql"} or engine.get_execution_options().get("textql_readonly") is not False:
        raise SqlSafetyError("Sandbox write engine required")
    result = validate_sql(sql, schema, dialect=dialect, mode="write")
    if not result.ok or result.normalized_sql is None:
        raise SqlSafetyError("; ".join(result.errors))
    statements = [_render(tree, dialect) for tree in _parse(result.normalized_sql, dialect, write=True)]
    started = monotonic()
    with engine.begin() as conn, _deadline(conn, timeout_s):
        if dialect == "mysql":
            affected = _run_statements(conn, statements)  # DDL commits implicitly; snapshots guard it
        else:
            conn.exec_driver_sql("BEGIN")
            db: sqlite3.Connection = conn.connection.driver_connection
            before = db.total_changes
            for statement in statements:
                with conn.exec_driver_sql(statement) as cursor:
                    if cursor.returns_rows:
                        while cursor.fetchmany(256):
                            pass
            affected = db.total_changes - before
    return WriteResult(statements=len(statements), rows_affected=affected,
                       elapsed_ms=int((monotonic() - started) * 1000))
