"""Safe post-processing of already-fetched rows: SQL over an in-memory table, and math expressions."""
from __future__ import annotations

import json
import math
import re
import sqlite3
from time import monotonic
from typing import Any

from simpleeval import FeatureNotAvailable, SimpleEval

from app.db.models import ColumnInfo, QueryResult, SqlSafetyError, TableSchema
from app.db.sqlite_safety import install_guards, set_deadline
from app.tools.sql_guard import validate_sql

MAX_ROWS = 50_000
MAX_EXPR = 200
_MATH = {n: getattr(math, n) for n in ("sqrt", "log", "log10", "exp", "sin", "cos", "tan", "floor", "ceil",
                                       "fabs", "pow", "radians", "degrees")}
_MATH.update(abs=abs, round=round, min=min, max=max)


class _Eval(SimpleEval):
    def _eval_attribute(self, node: Any) -> Any:  # no attribute access at all
        raise FeatureNotAvailable("attribute access is disabled")


def sanitize_columns(columns: list[str]) -> list[str]:
    """snake_case, unique, identifier-safe names."""
    out: list[str] = []
    for i, raw in enumerate(columns):
        name = re.sub(r"[^a-z0-9_]+", "_", str(raw).strip().lower()).strip("_") or f"col_{i + 1}"
        if name[0].isdigit():
            name = f"c_{name}"
        base, n = name, 2
        while name in out:
            name, n = f"{base}_{n}", n + 1
        out.append(name)
    return out


def _affinity(rows: list[list[Any]], i: int) -> str:
    vals = [r[i] for r in rows if r[i] is not None]
    if vals and all(isinstance(v, (int, bool)) for v in vals):
        return "INTEGER"
    if vals and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vals):
        return "REAL"
    return "TEXT"


def _cell(v: Any) -> Any:
    if v is None or isinstance(v, (int, float, str)):
        return v
    return json.dumps(v, default=str) if isinstance(v, (list, dict)) else str(v)


def compute_over_rows(columns: list[str], rows: list[list[Any]], sql: str) -> QueryResult:
    if len(rows) > MAX_ROWS:
        raise SqlSafetyError(f"Too many rows to compute over (max {MAX_ROWS})")
    names = sanitize_columns(columns)
    schema = [TableSchema(name="result", columns=[
        ColumnInfo(name=n, type=_affinity(rows, i)) for i, n in enumerate(names)], row_count=len(rows))]
    check = validate_sql(sql, schema, "sqlite", None, 1000)
    if not check.ok or check.normalized_sql is None:
        raise SqlSafetyError("; ".join(check.errors))
    conn = sqlite3.connect(":memory:")
    try:
        cols = ", ".join(f'"{c.name}" {c.type}' for c in schema[0].columns)
        conn.execute(f"CREATE TABLE result ({cols})")
        marks = ",".join("?" * len(names))
        conn.executemany(f"INSERT INTO result VALUES ({marks})",
                         ([_cell(v) for v in (list(r) + [None] * len(names))[:len(names)]] for r in rows))
        conn.commit()
        install_guards(conn, allow_writes=False)
        set_deadline(conn, 3)
        started = monotonic()
        try:
            cur = conn.execute(check.normalized_sql)
            out = cur.fetchmany(1001)
        except sqlite3.Error as e:
            raise SqlSafetyError(f"Compute failed: {e}") from None
        return QueryResult(columns=[d[0] for d in cur.description or []],
                           rows=[[_cell(v) for v in r] for r in out[:1000]], row_count=min(len(out), 1000),
                           truncated=len(out) > 1000, elapsed_ms=int((monotonic() - started) * 1000))
    finally:
        conn.close()


def evaluate_expression(expr: str) -> float:
    if len(expr) > MAX_EXPR:
        raise ValueError("Expression too long")
    value = _Eval(functions=dict(_MATH), names={"pi": math.pi, "e": math.e}).eval(expr)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError("Expression must evaluate to a number")
    return float(value)
