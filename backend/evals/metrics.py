"""Eval metrics: result matching, table recall, hallucination checks, aggregation."""
from __future__ import annotations

import math
import sqlite3
from pathlib import Path
from typing import Any

import sqlglot
from sqlglot import exp

from app.db.sqlite_safety import install_guards, set_deadline

REL_TOL, ABS_TOL = 1e-4, 0.01


def open_ro(path: Path, timeout_s: float = 30) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, check_same_thread=False)
    install_guards(conn, allow_writes=False)
    set_deadline(conn, timeout_s)
    return conn


def execute(path: Path, sql: str) -> list[tuple]:
    conn = open_ro(path)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


def load_schema(path: Path) -> dict[str, set[str]]:
    # trusted tooling on a read-only file; the guarded connection denies PRAGMA table_info(<name>)
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')")]
        return {n.lower(): {r[1].lower() for r in conn.execute(f'PRAGMA table_info("{n}")')} for n in names}
    finally:
        conn.close()


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _cell_eq(a: Any, b: Any) -> bool:
    if a is None or b is None:
        return a is b
    if _num(a) and _num(b):
        return math.isclose(a, b, rel_tol=REL_TOL, abs_tol=ABS_TOL)
    return str(a) == str(b)


def _sort_key(v: Any) -> tuple:
    if v is None:
        return (0, 0.0, "")
    return (1, round(float(v), 1), "") if _num(v) else (2, 0.0, str(v))


def _cols_equal(a: list, b: list) -> bool:
    return len(a) == len(b) and all(_cell_eq(x, y) for x, y in zip(sorted(a, key=_sort_key), sorted(b, key=_sort_key)))


def _match_columns(gold: list[tuple], pred: list[tuple]) -> list[int] | None:
    """Map each gold column to a distinct pred column holding the same values (extra pred columns allowed)."""
    if not gold or not pred or len(pred[0]) < len(gold[0]):
        return None
    gcols, pcols = list(zip(*gold)), list(zip(*pred))
    used: set[int] = set()
    order: list[int] = []
    for g in gcols:
        j = next((j for j, p in enumerate(pcols) if j not in used and _cols_equal(list(g), list(p))), None)
        if j is None:
            return None
        used.add(j)
        order.append(j)
    return order


def result_match(gold: list[tuple], pred: list[tuple], ordered: bool = False) -> bool:
    """Multiset row match (positional when ordered); column order free, extra pred columns tolerated."""
    if len(gold) != len(pred):
        return False
    if not gold:
        return True
    order = _match_columns(gold, pred)
    if order is None:
        return False
    proj = [tuple(row[j] for j in order) for row in pred]
    if not ordered:
        gold = sorted(gold, key=lambda r: tuple(map(_sort_key, r)))
        proj = sorted(proj, key=lambda r: tuple(map(_sort_key, r)))
    return all(_cell_eq(a, b) for g, p in zip(gold, proj) for a, b in zip(g, p))


def _parse(sql: str) -> exp.Expr | None:
    try:
        return sqlglot.parse_one(sql, read="sqlite")
    except Exception:  # noqa: BLE001
        return None


def has_order_by(sql: str) -> bool:
    tree = _parse(sql)
    return bool(tree is not None and tree.args.get("order"))


def _cte_names(tree: exp.Expr) -> set[str]:
    return {c.alias.lower() for c in tree.find_all(exp.CTE)}


def tables_in(sql: str) -> set[str]:
    tree = _parse(sql)
    if tree is None:
        return set()
    ctes = _cte_names(tree)
    return {t.name.lower() for t in tree.find_all(exp.Table) if t.name and t.name.lower() not in ctes}


def table_recall(gold_sql: str, selected: set[str]) -> float | None:
    gold = tables_in(gold_sql)
    return len(gold & {t.lower() for t in selected}) / len(gold) if gold else None


def hallucinations(sql: str, schema: dict[str, set[str]]) -> tuple[list[str], list[str]]:
    tree = _parse(sql)
    if tree is None:
        return [], []
    ctes = _cte_names(tree)
    aliases: dict[str, str] = {}
    bad_tables: list[str] = []
    for t in tree.find_all(exp.Table):
        name = t.name.lower()
        if name in ctes:
            continue
        aliases[(t.alias or t.name).lower()] = name
        if name not in schema and name not in bad_tables:
            bad_tables.append(name)
    known = {c for n in set(aliases.values()) if n in schema for c in schema[n]}
    derived = {a.alias.lower() for a in tree.find_all(exp.Alias)}
    derived |= {c.name.lower() for cte in tree.find_all(exp.CTE) for c in cte.args.get("alias").columns or []}
    bad_cols: list[str] = []
    for col in tree.find_all(exp.Column):
        name, qual = col.name.lower(), col.table.lower()
        if col.is_star or name in derived:
            continue
        if qual in aliases:
            ok = aliases[qual] not in schema or name in schema[aliases[qual]]
        elif qual:
            ok = True  # CTE or subquery alias
        else:
            ok = name in known or not known
        if not ok and name not in bad_cols:
            bad_cols.append(name)
    return bad_tables, bad_cols


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    k = (len(s) - 1) * p
    lo, hi = math.floor(k), math.ceil(k)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    recalls = [r["table_recall"] for r in rows if r.get("table_recall") is not None]
    lat = [r["latency_ms"] for r in rows]
    cost = [r.get("cost_usd", 0.0) for r in rows]
    return {
        "n": n,
        "execution_accuracy": round(sum(r["correct"] for r in rows) / n, 4) if n else 0.0,
        "unanswered": sum(r["status"] != "answered" for r in rows),
        "table_recall": round(_mean(recalls), 4),
        "hallucinated_table_rate": round(sum(bool(r["halluc_tables"]) for r in rows) / n, 4) if n else 0.0,
        "hallucinated_column_rate": round(sum(bool(r["halluc_columns"]) for r in rows) / n, 4) if n else 0.0,
        "avg_retries": round(_mean([r["retries"] for r in rows]), 3),
        "latency_p50_ms": round(percentile(lat, 0.5)),
        "latency_p95_ms": round(percentile(lat, 0.95)),
        "avg_tokens": round(_mean([r.get("tokens_in", 0) + r.get("tokens_out", 0) for r in rows])),
        "avg_cost_usd": round(_mean(cost), 6),
        "total_cost_usd": round(sum(cost), 6),
    }


def aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    diffs = sorted({r["difficulty"] for r in rows})
    return {"overall": summarize(rows),
            "by_difficulty": {d: summarize([r for r in rows if r["difficulty"] == d]) for d in diffs}}
