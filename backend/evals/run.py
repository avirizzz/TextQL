"""Benchmark runner: `python -m evals.run [--limit N] [--offline] [--concurrency 2]`."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid
from pathlib import Path
from time import monotonic
from typing import Any

from evals import metrics
from evals.report import write_report

QUESTIONS = Path(__file__).parent / "questions.jsonl"
DS = "retail"


def load_questions(limit: int | None) -> list[dict[str, Any]]:
    rows = [json.loads(line) for line in QUESTIONS.read_text().splitlines() if line.strip()]
    return rows[:limit] if limit else rows


def score(q: dict[str, Any], db: Path, schema: dict[str, set[str]], sql: str | None, tables: set[str],
          status: str, extra: dict[str, Any]) -> dict[str, Any]:
    row: dict[str, Any] = {"id": q["id"], "question": q["question"], "gold_sql": q["gold_sql"], "generated_sql": sql,
                           "difficulty": q["difficulty"], "tags": q.get("tags", []), "status": status, "error": None,
                           "correct": False, "halluc_tables": [], "halluc_columns": [], "retries": 0,
                           "latency_ms": 0, "tokens_in": 0, "tokens_out": 0, "cost_usd": 0.0, **extra}
    row["table_recall"] = metrics.table_recall(q["gold_sql"], tables or (metrics.tables_in(sql) if sql else set()))
    if sql:
        row["halluc_tables"], row["halluc_columns"] = metrics.hallucinations(sql, schema)
        try:
            gold = metrics.execute(db, q["gold_sql"])
            pred = metrics.execute(db, sql)
            row["correct"] = metrics.result_match(gold, pred, metrics.has_order_by(q["gold_sql"]))
        except Exception as exc:  # noqa: BLE001 - a bad generated query is a failed question, not a crash
            row["error"] = str(exc)[:200]
    row["passed"] = row["correct"]
    return row


async def ask(agent: Any, user: Any, q: dict[str, Any]) -> dict[str, Any]:
    """Run one question; approve expensive reads, skip clarifications, refuse writes."""
    thread, sql, tables, status, usage, err = str(uuid.uuid4()), None, set(), "unanswered", {}, None
    t0, resume, n_sql = monotonic(), None, 0
    for _ in range(4):
        pending = None
        async for e in agent.astream(thread_id=thread, user=user, datasource_id=DS,
                                     message=None if resume else q["question"], resume=resume):
            d = e.data
            if e.type == "sql":
                sql, n_sql = d.get("sql"), n_sql + 1
            elif e.type == "tables":
                tables = set(d.get("tables", []))
            elif e.type == "answer":
                status = "answered"
            elif e.type == "usage":
                usage = d
            elif e.type == "error":
                err = d.get("message")
                status = "error"
            elif e.type == "interrupt":
                pending = d
        if pending and pending.get("kind") == "approve_query":
            resume = {"approved": True}
            continue
        break
    return {"status": status, "error": err, "retries": max(0, n_sql - 1), "tables": tables, "sql": sql,
            "latency_ms": int((monotonic() - t0) * 1000), "tokens_in": usage.get("tokens_in", 0),
            "tokens_out": usage.get("tokens_out", 0), "cost_usd": usage.get("cost_usd", 0.0)}


async def run_online(questions: list[dict[str, Any]], concurrency: int, db: Path, schema: dict) -> list[dict[str, Any]]:
    from app.bootstrap import SYSTEM_USER, build_container, index_primaries, open_agent

    container = build_container()
    index_primaries(container)
    sem = asyncio.Semaphore(concurrency)
    rows: list[dict[str, Any]] = []
    async with open_agent(container) as agent:
        async def one(q: dict[str, Any]) -> None:
            async with sem:
                try:
                    r = await ask(agent, SYSTEM_USER, q)
                except Exception as exc:  # noqa: BLE001
                    r = {"status": "error", "error": str(exc)[:200], "sql": None, "tables": set()}
                extra = {k: r[k] for k in ("retries", "latency_ms", "tokens_in", "tokens_out", "cost_usd") if k in r}
                row = score(q, db, schema, r.get("sql"), r.get("tables", set()), r["status"], extra)
                row["error"] = row["error"] or r.get("error")
                rows.append(row)
                print(f"{q['id']} {'PASS' if row['passed'] else 'FAIL'} {row['latency_ms']}ms", flush=True)
        await asyncio.gather(*(one(q) for q in questions))
    return sorted(rows, key=lambda r: r["id"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--offline", action="store_true", help="score gold vs gold (harness self-test, no LLM)")
    ap.add_argument("--concurrency", type=int, default=2)
    args = ap.parse_args()

    from app.config import get_settings
    s = get_settings()
    db = Path(s.primary_db_url.removeprefix("sqlite:///"))
    schema, questions = metrics.load_schema(db), load_questions(args.limit)
    if args.offline:
        rows = [score(q, db, schema, q["gold_sql"], set(), "answered", {}) for q in questions]
    else:
        if not s.llm_enabled:
            print("No GROQ_API_KEY configured: use --offline or set the key in backend/.env")
            return 1
        rows = asyncio.run(run_online(questions, max(1, min(args.concurrency, 4)), db, schema))
    report = write_report(rows, "offline" if args.offline else "live")
    o = report["summary"]
    print(f"accuracy {o['execution_accuracy']:.1%} · recall {o['table_recall']:.1%} · p95 {o['latency_p95_ms']}ms "
          f"· ${o['total_cost_usd']:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
