"""Streamed agent events (SSE). Mirrored in frontend/src/lib/types.ts."""
from __future__ import annotations

import json
from typing import Any, Literal

from pydantic import BaseModel, Field

EventType = Literal[
    "run_started", "node", "plan", "token", "tables", "schema", "sql", "validation", "result",
    "chart", "shell", "interrupt", "answer", "usage", "error", "done",
]
InterruptKind = Literal["clarify", "approve_query", "approve_write"]
ChartType = Literal["bar", "line", "area", "pie", "scatter", "kpi", "table"]


class ChartSpec(BaseModel):
    type: ChartType
    x: str | None = None
    y: list[str] = Field(default_factory=list)
    series: str | None = None
    title: str = ""


class AgentEvent(BaseModel):
    type: EventType
    data: dict[str, Any] = Field(default_factory=dict)

    def sse(self) -> dict[str, str]:
        return {"event": self.type, "data": json.dumps(self.data, default=str)}


def ev(type_: EventType, **data: Any) -> AgentEvent:
    return AgentEvent(type=type_, data=data)
