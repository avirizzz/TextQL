"""Compact ANSI trace lines for streamed agent events (`ask`)."""
from __future__ import annotations

from typing import Any

from app.db.models import QueryResult
from app.shell.ansi import Style
from app.shell.render import render_result


def trace_lines(event: Any, st: Style) -> list[str]:
    typ = event.type
    d: dict[str, Any] = event.data
    if typ == "node" and d.get("status") == "start":
        return [st.dim(f"  > {d.get('label') or d.get('node')}")]
    if typ == "plan":
        return [st.dim("  plan: " + "; ".join(map(str, d.get("steps", [])))[:300])]
    if typ == "tables":
        return [st.cyan("  tables: ") + ", ".join(d.get("tables", []))]
    if typ == "sql":
        tag = f"  sql (attempt {d['attempt']}):" if d.get("attempt") else "  sql:"
        return [st.magenta(tag)] + ["    " + ln for ln in str(d.get("sql", "")).splitlines()]
    if typ == "validation":
        return [st.green("  validation: ok") if d.get("ok") else st.red("  validation: " + "; ".join(d.get("errors", []))[:300])]
    if typ == "result" and "columns" in d:
        res = QueryResult(columns=d["columns"], rows=d.get("rows", [])[:10], row_count=min(len(d.get("rows", [])), 10),
                          truncated=False, elapsed_ms=d.get("elapsed_ms", 0))
        extra = d.get("row_count", len(d.get("rows", [])))
        lines = render_result(res, st, width=110)[:-1]
        return lines + [st.dim(f"  ({extra} row(s) total)")]
    if typ == "interrupt":
        return _interrupt_lines(d, st)
    if typ == "answer":
        return ["", st.bold(st.green(str(d.get("text", ""))))] + [st.dim("  caveat: " + c) for c in d.get("caveats", [])]
    if typ == "error":
        return [st.red(f"  error: {d.get('message', '')}")] + [st.dim("  hint: " + x) for x in d.get("suggestions", [])]
    if typ == "usage":
        return [st.dim(f"  tokens {d.get('tokens_in', 0)}+{d.get('tokens_out', 0)}  retries {d.get('retries', 0)}")]
    return []


def _interrupt_lines(d: dict[str, Any], st: Style) -> list[str]:
    if d.get("kind") == "clarify":
        options = [f"    {i}. {option}" for i, option in enumerate(d.get("options") or [], 1)]
        lines = [st.yellow(f"  {d.get('message') or d.get('question') or 'Can you say more?'}"), *options]
        return lines + [st.dim("  type your answer (or a number), or 'cancel'")]
    if d.get("kind") == "approve_query":
        return [st.yellow(f"  {d.get('reason') or 'This query is expensive.'}"),
                st.dim("  type 'yes' to run it, anything else cancels")]
    return [st.yellow("  this step needs the web UI; ask it in Chat.")]
