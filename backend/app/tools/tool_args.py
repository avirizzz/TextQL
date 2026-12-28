"""Argument schemas for the agent's tools."""
from __future__ import annotations

from pydantic import BaseModel, Field


class Question(BaseModel):
    question: str = Field(description="Natural-language question or keywords")


class Tables(BaseModel):
    tables: list[str] = Field(description="Table names (max 7)")


class Values(BaseModel):
    table: str
    column: str
    hint: str | None = Field(default=None, description="Optional substring to filter values")


class Focus(BaseModel):
    tables: list[str] = Field(description="Tables to point at on the user's schema diagram (max 7)")
    columns: dict[str, list[str]] = Field(default_factory=dict, description="Optional table -> columns to accent")
    reason: str = Field(description="One plain-English sentence telling a non-technical user why these are shown")


class Sql(BaseModel):
    sql: str = Field(description="A single read-only SELECT/WITH statement")


class Compute(BaseModel):
    sql: str | None = Field(default=None, description="SELECT over table `result` (the last query result)")
    expression: str | None = Field(default=None, description="Math expression, e.g. (120-100)/100*100")


class Chart(BaseModel):
    preference: str = Field(default="auto", description="auto|bar|line|area|pie|scatter|table")


class Search(BaseModel):
    query: str


class Url(BaseModel):
    url: str


class Command(BaseModel):
    command: str
