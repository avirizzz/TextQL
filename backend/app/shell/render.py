"""Result rendering: box tables, expanded, csv, json, line."""
from __future__ import annotations

import csv
import io
import json
from typing import Any

from app.db.models import QueryResult
from app.shell.ansi import Style, clean_input

MAX_DISPLAY_ROWS = 200
MAX_OUTPUT_BYTES = 64 * 1024
MODES = ("table", "csv", "json", "line")


def cell(value: Any) -> tuple[str, str]:
    """Return (text, kind) with kind in num|null|text."""
    if value is None:
        return "NULL", "null"
    if isinstance(value, bool):
        return str(value).lower(), "text"
    if isinstance(value, (int, float)):
        return (f"{value:.10g}" if isinstance(value, float) else str(value)), "num"
    return " ".join(str(value).split()) or "''", "text"


def _fit(widths: list[int], limit: int) -> list[int]:
    widths = [min(w, 40) for w in widths]
    while sum(widths) + 3 * len(widths) + 1 > limit and max(widths) > 6:
        widths[widths.index(max(widths))] -= 1
    return widths


def _trim(text: str, width: int) -> str:
    return text if len(text) <= width else text[: max(width - 1, 1)] + "…"


def _table(res: QueryResult, rows: list[list[Any]], st: Style, width: int) -> list[str]:
    cells = [[cell(v) for v in row] for row in rows]
    widths = _fit([max([len(c)] + [len(r[i][0]) for r in cells]) for i, c in enumerate(res.columns)], width)
    num = [bool(cells) and all(r[i][1] in ("num", "null") for r in cells) for i in range(len(res.columns))]

    def rule(l: str, m: str, r: str) -> str:
        return st.gray(l + m.join("─" * (w + 2) for w in widths) + r)

    bar = st.gray("│")
    head = bar + bar.join(" " + st.bold(st.cyan(_trim(c, w).rjust(w) if n else _trim(c, w).ljust(w))) + " "
                                  for c, w, n in zip(res.columns, widths, num)) + bar
    out = [rule("┌", "┬", "┐"), head, rule("├", "┼", "┤")]
    for row in cells:
        parts = []
        for i, (text, kind) in enumerate(row):
            t = _trim(text, widths[i])
            padded = t.rjust(widths[i]) if num[i] else t.ljust(widths[i])
            parts.append(" " + (st.dim(padded) if kind == "null" else st.green(padded) if kind == "num" else padded) + " ")
        out.append(bar + bar.join(parts) + bar)
    out.append(rule("└", "┴", "┘"))
    return out


def _expanded(res: QueryResult, rows: list[list[Any]], st: Style) -> list[str]:
    pad = max((len(c) for c in res.columns), default=0)
    out: list[str] = []
    for n, row in enumerate(rows, 1):
        out.append(st.yellow(f"-[ RECORD {n} ]-----"))
        for col, v in zip(res.columns, row):
            text, kind = cell(v)
            out.append(f"{st.cyan(col.ljust(pad))} | {st.dim(text) if kind == 'null' else text}")
    return out


def render_result(res: QueryResult, st: Style, *, mode: str = "table", expanded: bool = False,
                  width: int = 120, show_time: bool = False) -> list[str]:
    res = res.model_copy(update={"columns": [clean_input(c) for c in res.columns]})
    rows = [[clean_input(v) if isinstance(v, str) else v for v in row] for row in res.rows[:MAX_DISPLAY_ROWS]]
    if mode == "csv":
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(res.columns)
        w.writerows(rows)
        out = buf.getvalue().rstrip("\n").split("\n")
    elif mode == "json":
        out = json.dumps([dict(zip(res.columns, r)) for r in rows], default=str, indent=2).split("\n")
    elif mode == "line" or expanded:
        out = _expanded(res, rows, st) if expanded else _line(res, rows, st)
    else:
        out = _table(res, rows, st, width)
    n = res.row_count
    foot = f"({n} row{'' if n == 1 else 's'})"
    if len(rows) < n:
        foot = f"(showing first {len(rows)} of {n} rows)"
    if res.truncated:
        foot += f"  -- capped at {n} rows by the safety layer"
    out.append(st.dim(foot))
    if show_time:
        out.append(st.dim(f"Time: {res.elapsed_ms} ms"))
    return _cap_bytes(out, st)


def _line(res: QueryResult, rows: list[list[Any]], st: Style) -> list[str]:
    pad = max((len(c) for c in res.columns), default=0)
    out: list[str] = []
    for row in rows:
        out += [f"{st.cyan(c.rjust(pad))} = {cell(v)[0]}" for c, v in zip(res.columns, row)] + [""]
    return out[:-1]


def _cap_bytes(lines: list[str], st: Style) -> list[str]:
    total = 0
    for i, line in enumerate(lines):
        total += len(line.encode()) + 2
        if total > MAX_OUTPUT_BYTES:
            return lines[:i] + [st.yellow("-- output truncated at 64 KB")]
    return lines
