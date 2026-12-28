"""Answer each part of a multi-part question through the same guarded, read-only path."""
from __future__ import annotations

import asyncio

from app.agent.deps import emit, run_ctx
from app.agent.execution_nodes import _read, _read_summary
from app.agent.operation_nodes import prepare_operation
from app.agent.state import AgentState
from app.db.models import QueryResult

PREVIEW_ROWS, PREVIEW_COLUMNS = 10, 8


def _table(result: QueryResult) -> str:
    """Small markdown preview, so every part stays visible in one answer."""
    if not result.rows or (len(result.rows) == 1 and len(result.columns) == 1):
        return ""

    def cell(value: object) -> str:
        return str("" if value is None else value).replace("\n", " ").replace("|", "\\|")[:60]

    columns = result.columns[:PREVIEW_COLUMNS]
    lines = ["| " + " | ".join(map(cell, columns)) + " |", "|" + " --- |" * len(columns)]
    lines += ["| " + " | ".join(map(cell, row[:PREVIEW_COLUMNS])) + " |" for row in result.rows[:PREVIEW_ROWS]]
    return "\n\n" + "\n".join(lines)


async def split_operations(state: AgentState) -> AgentState:
    ctx = run_ctx()
    parts: list[str] = []
    tables: set[str] = set()
    columns: set[str] = set()
    last_sql = ""
    for number, task in enumerate(state.get("subtasks") or [], 1):
        title = f"**{number}. {task['question']}**"
        prepared = await prepare_operation({**state, "question": task["question"], "intent": "data_question",
                                            "proposal": ""})
        if prepared.get("operation") != "read":  # never a write from a split question
            parts.append(f"{title}\n\nI could not answer this part safely. Ask it on its own.")
            continue
        if prepared.get("plan", {}).get("requires_approval"):
            parts.append(f"{title}\n\nThis part may scan a lot of data. Ask it on its own to approve it.")
            continue
        sql = prepared["sql"]
        try:
            result = await asyncio.to_thread(_read, ctx, sql)
        except Exception:  # noqa: BLE001 - driver errors can expose internals
            parts.append(f"{title}\n\nThe database could not run this part.")
            continue
        emit("result", **result.model_dump(), sql=sql)
        check = prepared.get("validation") or {}
        tables.update(check.get("tables") or [])
        columns.update(check.get("columns") or [])
        last_sql = ctx.sql = sql
        parts.append(f"{title}\n\n{_read_summary(result)}{_table(result)}")
    return {"direct": "\n\n".join(parts), "sql": last_sql, "operation": "read",
            "validation": {"tables": sorted(tables), "columns": sorted(columns)}}
