"""Retrieval hit models."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class TableHit(BaseModel):
    table: str
    score: float
    description: str = ""
    matched_columns: list[str] = Field(default_factory=list)


class GlossaryHit(BaseModel):
    term: str
    definition: str
    sql_hint: str | None = None
    score: float


class ExampleHit(BaseModel):
    question: str
    sql: str
    score: float
    source: Literal["seed", "verified"]
