"""Writes the evaluation report as JSON (for the UI) and Markdown (for humans)."""
from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from evals.metrics import aggregate

REPORTS = Path(os.environ.get("EVALS_REPORT_DIR") or Path(__file__).parent / "reports")


def _md(report: dict[str, Any]) -> str:
    o = report["summary"]
    lines = [
        f"# TextQL evaluation ({report['mode']})", f"_{report['generated_at']}_", "",
        "| metric | value |", "|---|---|",
        f"| questions | {o['n']} |", f"| execution accuracy | {o['execution_accuracy']:.1%} |",
        f"| table recall | {o['table_recall']:.1%} |", f"| unanswered | {o['unanswered']} |",
        f"| hallucinated tables | {o['hallucinated_table_rate']:.1%} |",
        f"| hallucinated columns | {o['hallucinated_column_rate']:.1%} |",
        f"| avg retries | {o['avg_retries']} |", f"| latency p50 / p95 | {o['latency_p50_ms']} / {o['latency_p95_ms']} ms |",
        f"| avg tokens | {o['avg_tokens']} |", f"| cost / question | ${o['avg_cost_usd']:.4f} |", "",
        "## By difficulty", "| difficulty | n | accuracy |", "|---|---|---|",
    ]
    lines += [f"| {d} | {s['n']} | {s['execution_accuracy']:.1%} |" for d, s in report["by_difficulty"].items()]
    failed = [r for r in report["results"] if not r["passed"]]
    if failed:
        lines += ["", "## Failed questions"]
        lines += [f"- **{r['id']}** {r['question']} — {r.get('error') or 'wrong result'}" for r in failed[:40]]
    return "\n".join(lines) + "\n"


def write_report(rows: list[dict[str, Any]], mode: str) -> dict[str, Any]:
    agg = aggregate(rows)
    now = datetime.now(UTC)
    report = {"generated_at": now.isoformat(timespec="seconds"), "mode": mode, "summary": agg["overall"],
              "by_difficulty": agg["by_difficulty"], "results": rows}
    REPORTS.mkdir(exist_ok=True)
    stamp = now.strftime("%Y%m%d-%H%M%S")
    for name in (f"{stamp}", "latest"):
        (REPORTS / f"{name}.json").write_text(json.dumps(report, indent=1, default=str))
        (REPORTS / f"{name}.md").write_text(_md(report))
    return report
