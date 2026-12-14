"""Deterministic chart-type selection from a result set."""
from __future__ import annotations

import re
from typing import Any

from app.agent.events import ChartSpec

_DATE_NAME = re.compile(r"(date|month|week|year|quarter|period|_at|_on|day|time)$", re.IGNORECASE)
_DATE_VAL = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?([ T]\d{2}:\d{2}.*)?$|^\d{4}-?Q[1-4]$", re.IGNORECASE)
_SHARE = re.compile(r"\b(share|percent\w*|percentage|breakdown|proportion|distribution|split)\b", re.IGNORECASE)
_PREFS = {"auto", "bar", "line", "area", "pie", "scatter", "table"}


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _numeric(rows: list[list[Any]], i: int) -> bool:
    vals = [r[i] for r in rows if i < len(r) and r[i] is not None]
    return bool(vals) and all(_is_num(v) for v in vals)


def _temporal(name: str, rows: list[list[Any]], i: int) -> bool:
    vals = [r[i] for r in rows if i < len(r) and r[i] is not None]
    if vals and all(isinstance(v, str) and _DATE_VAL.match(v.strip()) for v in vals):
        return True
    if not vals or not _DATE_NAME.search(name):
        return False
    # Date-ish name: strings (e.g. "Jan 2024") or year-like integers (2023)
    return all(isinstance(v, str) or (isinstance(v, int) and not isinstance(v, bool) and 1900 <= v <= 2100)
               for v in vals)


def make_chart(columns: list[str], rows: list[list[Any]], question: str = "",
               preference: str = "auto") -> ChartSpec:
    title = (question or "").strip()[:80]
    pref = preference if preference in _PREFS else "auto"
    table = ChartSpec(type="table", title=title)
    if not columns or not rows or pref == "table":
        return table
    temporal = [i for i, c in enumerate(columns) if _temporal(c, rows, i)]
    nums = [i for i in range(len(columns)) if _numeric(rows, i) and i not in temporal]
    cats = [i for i in range(len(columns)) if i not in nums and i not in temporal]
    if len(rows) == 1 and nums and pref == "auto":
        return ChartSpec(type="kpi", y=[columns[i] for i in nums], title=title)
    name = columns.__getitem__
    # Long format: (x, series, y)
    if len(nums) == 1 and len(cats) + len(temporal) == 2:
        x = temporal[0] if temporal else cats[0]
        s = next(i for i in (cats + temporal) if i != x)
        kind = pref if pref in ("bar", "line", "area") else ("line" if temporal else "bar")
        return ChartSpec(type=kind, x=name(x), y=[name(nums[0])], series=name(s), title=title)
    x = temporal[0] if temporal else (cats[0] if cats else None)
    if x is not None and nums:
        ys = [name(i) for i in nums]
        if pref == "scatter" and len(nums) >= 2:
            return ChartSpec(type="scatter", x=name(nums[0]), y=[name(nums[1])], title=title)
        n_cat = len({str(r[x]) for r in rows})
        pie_ok = len(nums) == 1 and n_cat <= 8 and not temporal
        if pref == "pie":
            kind = "pie" if pie_ok else "bar"
        elif pref in ("bar", "line", "area"):
            kind = pref
        elif temporal:
            kind = "area" if len(nums) == 1 and len(rows) > 24 else "line"
        elif pie_ok and _SHARE.search(question or ""):
            kind = "pie"
        else:
            kind = "bar"
        return ChartSpec(type=kind, x=name(x), y=[ys[0]] if kind == "pie" else ys, title=title)
    if len(nums) >= 2 and x is None:
        return ChartSpec(type="scatter", x=name(nums[0]), y=[name(nums[1])], title=title)
    return table
