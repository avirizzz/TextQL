"""Markdown renderers for MCP tool output (readable in any client)."""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

MAX_CELL = 80


def _cell(v: Any) -> str:
    s = "" if v is None else str(v)
    s = s.replace("|", "\\|").replace("\n", " ")
    return s if len(s) <= MAX_CELL else s[: MAX_CELL - 1] + "…"


def md_table(columns: Sequence[str], rows: Sequence[Sequence[Any]]) -> str:
    """GitHub-style table; empty result gets a short note."""
    if not columns:
        return "_no columns_"
    head = "| " + " | ".join(_cell(c) for c in columns) + " |"
    sep = "|" + "|".join(" --- " for _ in columns) + "|"
    body = ["| " + " | ".join(_cell(v) for v in r) + " |" for r in rows]
    return "\n".join([head, sep, *(body or ["| _no rows_ |"])])


def query_result(res: Any, sql: str, source: str = "") -> str:
    """Rows as a table plus a one-line footer and the data source."""
    note = " (truncated at the row cap)" if getattr(res, "truncated", False) else ""
    foot = f"_{res.row_count} row(s){note}_"
    cite = f"\n\n**Source:** {source}" if source else ""
    return f"{md_table(res.columns, res.rows)}\n\n{foot}\n\n```sql\n{sql}\n```{cite}"


def plan_text(plan: Any) -> str:
    d = plan.model_dump()
    steps = d.get("steps") or []
    lines = "\n".join(f"- {s}" for s in steps) if steps else "_no plan rows_"
    extra = {k: v for k, v in d.items() if k not in ("steps",) and v not in (None, "", [])}
    meta = "\n".join(f"- **{k}**: {v}" for k, v in extra.items())
    return f"{lines}\n\n{meta}".strip()
