"""Distinct column value lookup for the agent (identifiers validated, hint bound)."""
from __future__ import annotations

from typing import Any

import structlog
from cachetools import TTLCache
from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.db.models import TableSchema

log = structlog.get_logger()
_cache: TTLCache[tuple[str, str, str, str], list[str]] = TTLCache(maxsize=512, ttl=300)
_ESC = "!"


def _like_pattern(hint: str) -> str:
    esc = hint.replace(_ESC, _ESC * 2).replace("%", _ESC + "%").replace("_", _ESC + "_")
    return f"%{esc.lower()}%"


def _resolve(schema: list[TableSchema], table: str, column: str) -> tuple[str, str]:
    for t in schema:
        if t.name.lower() == table.lower():
            for c in t.columns:
                if c.name.lower() == column.lower():
                    return t.name, c.name
            raise ValueError(f"unknown column {table}.{column}")
    raise ValueError(f"unknown table {table}")


def get_column_values(engine: Engine, schema: list[TableSchema], table: str, column: str,
                      hint: str | None = None, limit: int = 20) -> list[str]:
    tbl, col = _resolve(schema, table, column)
    limit = max(1, min(int(limit), 200))
    key = (str(engine.url), tbl, col, f"{hint or ''}|{limit}")
    if key in _cache:
        return list(_cache[key])
    q = engine.dialect.identifier_preparer.quote_identifier
    qt, qc = q(tbl), q(col)
    sql = f"SELECT DISTINCT {qc} FROM {qt} WHERE {qc} IS NOT NULL"
    params: dict[str, Any] = {"lim": limit}
    if hint:
        cast = "CHAR" if engine.dialect.name == "mysql" else "TEXT"
        sql += f" AND LOWER(CAST({qc} AS {cast})) LIKE :hint ESCAPE '{_ESC}'"
        params["hint"] = _like_pattern(hint)
    sql += f" ORDER BY {qc} LIMIT :lim"
    with engine.connect() as conn:
        rows = conn.execute(text(sql), params).fetchall()
    values = [str(r[0]) for r in rows]
    _cache[key] = values
    log.debug("column_values", table=tbl, column=col, n=len(values))
    return values
