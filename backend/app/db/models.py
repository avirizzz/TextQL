"""Schema and SQL result models shared by db, tools, agent and API."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ColumnInfo(BaseModel):
    name: str
    type: str
    nullable: bool = True
    primary_key: bool = False
    description: str = ""
    pii: bool = False


class ForeignKey(BaseModel):
    column: str
    ref_table: str
    ref_column: str


class TableSchema(BaseModel):
    name: str
    columns: list[ColumnInfo]
    foreign_keys: list[ForeignKey] = Field(default_factory=list)
    row_count: int | None = None
    description: str = ""


class ValidationResult(BaseModel):
    ok: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    normalized_sql: str | None = None
    statement_kind: Literal["read", "write"] = "read"
    destructive: bool = False  # DROP, or DELETE/UPDATE without WHERE
    tables: list[str] = Field(default_factory=list)
    columns: list[str] = Field(default_factory=list)


class PlanResult(BaseModel):
    steps: list[str]
    full_scans: list[str] = Field(default_factory=list)
    est_rows_scanned: int = 0
    requires_approval: bool = False


class QueryResult(BaseModel):
    columns: list[str]
    rows: list[list[Any]]
    row_count: int
    truncated: bool = False
    elapsed_ms: int = 0


class WriteResult(BaseModel):
    statements: int
    rows_affected: int
    elapsed_ms: int = 0
    messages: list[str] = Field(default_factory=list)


class TranspileResult(BaseModel):
    ok: bool
    sql: str | None = None
    source_dialect: str
    target_dialect: str
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    tested_on_target: bool = False  # True when EXPLAIN ran on a live target DB
    target_message: str | None = None


class SqlSafetyError(Exception):
    """Raised when SQL is rejected by the guard."""
