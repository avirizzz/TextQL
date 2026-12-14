"""Graph state schemas (TypedDict + reducers). Only JSON-serializable values are stored."""
from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


def merge_results(old: list[dict], new: list[dict]) -> list[dict]:
    """Append-only reducer; an item {"_reset": True} clears the list (start of a new turn)."""
    if new and any(n.get("_reset") for n in new):
        return [n for n in new if not n.get("_reset")]
    return (old or []) + (new or [])


class AgentState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    raw_question: str
    question: str
    ds_id: str
    attachments: list[dict]
    attachment_notes: list[str]
    intent: str
    route: dict[str, Any]
    clarified: bool
    suspicious: bool
    refused: bool
    direct: str  # ready-made reply (smalltalk, refusal)
    subtasks: list[dict]
    prefs: dict[str, Any]
    facts: list[str]
    procedures: list[str]
    summary: str
    summary_upto: int
    sub_results: Annotated[list[dict], merge_results]
    schema_info: dict[str, Any]
    write: dict[str, Any]
    research: dict[str, Any]
    answer: dict[str, Any]
    run_id: str
    status: str
    trace: Annotated[list[str], operator.add]
    actor_id: int
    terminal_only: bool
    sql: str
    operation: str
    lane: str
    validation: dict[str, Any]
    plan: dict[str, Any]
    approval: dict[str, Any]
    proposal: str  # last suggested DDL from design advice, applied on request
    project: dict[str, Any]  # draft database designed from project requirements
    project_create: bool
    open_datasource: str


class SqlState(TypedDict, total=False):
    question: str
    subtask_id: str
    multi: bool
    ds_id: str
    prefs: dict[str, Any]
    facts: list[str]
    procedures: list[str]
    retrieved: dict[str, Any]
    selected: list[dict]  # [{name, reason, columns, score}]
    schema_text: str
    value_hints: list[str]
    draft: dict[str, Any]
    attempt: int
    errors: list[dict]
    validation: dict[str, Any]
    plan: dict[str, Any]
    result: dict[str, Any]
    best: dict[str, Any]  # last valid-but-suspicious result, kept as fallback
    sanity_retried: bool
    notes: list[str]
    status: str
    denied: bool
    sub_results: Annotated[list[dict], merge_results]
