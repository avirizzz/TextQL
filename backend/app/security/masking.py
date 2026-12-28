"""Mask personal data in a query result before a non-admin (or a model acting for one) sees it."""
from __future__ import annotations

from typing import Any

from app.db.introspect import apply_docs
from app.db.models import QueryResult, TableSchema
from app.security.pii import guess_pii_columns, mask_rows, redact_text

_EXTRA = {"full_name", "home_address"}


def pii_names(schema: list[TableSchema], docs: Any, columns: list[str]) -> set[str]:
    tagged = {c.name for t in apply_docs(schema, docs.tables) for c in t.columns if c.pii} if docs else set()
    return tagged | set(guess_pii_columns(columns)) | _EXTRA


def mask_result(result: QueryResult, schema: list[TableSchema], docs: Any) -> QueryResult:
    rows = mask_rows(result.columns, result.rows, pii_names(schema, docs, result.columns))
    result.rows = [[redact_text(v) if isinstance(v, str) else v for v in row] for row in rows]
    return result
