"""Pydantic schemas for structured LLM output."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Intent = Literal["data_question", "follow_up", "schema_question", "sandbox_write", "design_advice", "design_project", "research", "shell",
                 "smalltalk", "off_topic", "ambiguous", "remember"]


class _Lenient(BaseModel):
    model_config = ConfigDict(extra="ignore")


def _unit(v: float) -> float:
    return max(0.0, min(1.0, float(v)))


class MemoryOp(_Lenient):
    op: Literal["remember"] = "remember"
    text: str = ""


class RouteDecision(_Lenient):
    intent: Intent = "data_question"
    needs_decomposition: bool = False
    confidence: float = 0.8
    standalone_question: str = ""
    clarifying_question: str = ""
    options: list[str] = Field(default_factory=list)
    reason: str = ""
    memory_ops: list[MemoryOp] = Field(default_factory=list)

    clamp = field_validator("confidence")(lambda cls, v: _unit(v))


class Subtask(_Lenient):
    id: str = ""
    question: str


class Decomposition(_Lenient):
    subtasks: list[Subtask] = Field(default_factory=list)


class TableChoice(_Lenient):
    name: str
    reason: str = ""
    columns: list[str] = Field(default_factory=list)


class TableSelection(_Lenient):
    tables: list[TableChoice] = Field(default_factory=list)


class SqlDraft(_Lenient):
    plan: list[str] = Field(default_factory=list)
    sql: str
    tables_used: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    confidence: float = 0.7

    clamp = field_validator("confidence")(lambda cls, v: _unit(v))


class WriteDraft(_Lenient):
    sql: str
    summary: str = ""
    destructive: bool = False


class ShellCommand(_Lenient):
    command: str
    reason: str = ""


class AnswerMeta(_Lenient):
    confidence: float = 0.7
    caveats: list[str] = Field(default_factory=list)
    followups: list[str] = Field(default_factory=list)

    clamp = field_validator("confidence")(lambda cls, v: _unit(v))


class SqlFix(_Lenient):
    sql: str
    explanation: str = ""


class SqlExplanation(_Lenient):
    explanation: str
    steps: list[str] = Field(default_factory=list)
