"""Text extraction and tabular import for uploaded documents."""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import Engine, inspect

MAX_PDF_PAGES = 30
MAX_TEXT_CHARS = 60_000
MAX_ROWS = 50_000
_TABLE_NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")
_KEYWORDS = {
    "select", "from", "where", "group", "order", "by", "having", "limit", "offset", "join", "inner", "outer",
    "left", "right", "on", "as", "table", "index", "view", "create", "drop", "alter", "insert", "update",
    "delete", "into", "values", "set", "and", "or", "not", "null", "in", "is", "like", "between", "case",
    "when", "then", "else", "end", "union", "all", "distinct", "primary", "key", "foreign", "references",
    "default", "check", "unique", "constraint", "pragma", "attach", "detach", "transaction", "commit",
    "rollback", "exists", "cross", "natural", "using", "with", "replace", "trigger", "vacuum", "column",
}


def sanitize_identifiers(names: list[Any]) -> list[str]:
    """snake_case, unique, not SQL keywords, <= 63 chars."""
    out: list[str] = []
    for i, raw in enumerate(names):
        text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", str(raw).strip())
        name = re.sub(r"[^a-z0-9_]+", "_", text.lower()).strip("_")[:60] or f"col_{i + 1}"
        if name[0].isdigit() or name in _KEYWORDS:
            name = f"c_{name}"
        base, n = name, 2
        while name in out:
            name, n = f"{base}_{n}", n + 1
        out.append(name)
    return out


def extract_text(path: Path) -> str:
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        parts: list[str] = []
        for page in reader.pages[:MAX_PDF_PAGES]:
            parts.append(page.extract_text() or "")
            if sum(map(len, parts)) >= MAX_TEXT_CHARS:
                break
        return "\n".join(parts)[:MAX_TEXT_CHARS]
    if ext in (".txt", ".md", ".sql"):
        return path.read_bytes()[:MAX_TEXT_CHARS * 4].decode("utf-8", errors="replace")[:MAX_TEXT_CHARS]
    raise ValueError(f"cannot extract text from {ext or 'file'}")


def _json_safe(v: Any) -> Any:
    if v is None or (not isinstance(v, (str, bytes)) and pd.isna(v)):
        return None
    if hasattr(v, "isoformat"):
        return v.isoformat()
    if hasattr(v, "item"):  # numpy scalar
        v = v.item()
    if isinstance(v, bytes):
        return v.hex()
    return v if isinstance(v, (str, int, float, bool)) else str(v)


def read_table(path: Path) -> tuple[list[str], list[list[Any]]]:
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".csv":
        with path.open(encoding="utf-8", errors="replace", newline="") as f:
            sample = f.read(8192)
        try:
            delim = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
        except csv.Error:
            delim = ","
        df = pd.read_csv(path, sep=delim, nrows=MAX_ROWS, encoding="utf-8", encoding_errors="replace")
    elif ext == ".xlsx":
        df = pd.read_excel(path, sheet_name=0, nrows=MAX_ROWS, engine="openpyxl")
    else:
        raise ValueError(f"unsupported table file {ext or 'file'}")
    columns = sanitize_identifiers(list(df.columns))
    rows = [[_json_safe(v) for v in rec] for rec in df.astype(object).itertuples(index=False, name=None)]
    return columns, rows


def _affinity(rows: list[list[Any]], i: int) -> str:
    vals = [r[i] for r in rows if r[i] is not None]
    if vals and all(isinstance(v, (int, bool)) for v in vals):
        return "INTEGER"
    if vals and all(isinstance(v, (int, float)) for v in vals):
        return "REAL"
    return "TEXT"


_QUOTE = {"sqlite": '"', "mysql": "`"}
_MYSQL_TYPES = {"INTEGER": "BIGINT", "REAL": "DOUBLE", "TEXT": "LONGTEXT"}


def _bind(v: Any) -> Any:
    if isinstance(v, bool):
        return int(v)
    return json.dumps(v, default=str) if isinstance(v, (list, dict)) else v


def import_table(engine_rw: Engine, table_name: str, columns: list[str], rows: list[list[Any]]) -> int:
    """Create table_name on a writable sandbox engine and insert rows in one transaction."""
    if not _TABLE_NAME.match(table_name or ""):
        raise ValueError("invalid table name")
    dialect = engine_rw.dialect.name
    if dialect not in _QUOTE:
        raise ValueError("import is only supported for SQLite and MySQL sandboxes")
    if engine_rw.get_execution_options().get("textql_readonly", True):
        raise PermissionError("writable sandbox connection required")
    if not columns or len(rows) > MAX_ROWS:
        raise ValueError("no columns or too many rows")
    cols = sanitize_identifiers(columns)
    if table_name in set(inspect(engine_rw).get_table_names()):
        raise ValueError(f"table {table_name} already exists")
    q, mark = _QUOTE[dialect], "%s" if dialect == "mysql" else "?"
    types = _MYSQL_TYPES if dialect == "mysql" else {}
    ddl = ", ".join(f"{q}{c}{q} {types.get(t := _affinity(rows, i), t)}" for i, c in enumerate(cols))
    insert = f"INSERT INTO {q}{table_name}{q} VALUES ({','.join([mark] * len(cols))})"
    data = [tuple(_bind(v) for v in (list(r) + [None] * len(cols))[:len(cols)]) for r in rows]
    with engine_rw.begin() as conn:
        conn.exec_driver_sql(f"CREATE TABLE {q}{table_name}{q} ({ddl})")
        if data:
            conn.exec_driver_sql(insert, data)
    return len(data)
