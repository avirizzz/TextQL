import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from evals import report as report_mod
from evals.run import load_questions, score
from evals import metrics

BACKEND = Path(__file__).resolve().parents[1]
DB = BACKEND.parent / "data" / "textql_retail.sqlite"


@pytest.fixture(scope="module", autouse=True)
def retail_db():  # generated file, absent on a fresh clone
    if not DB.exists():
        subprocess.run([sys.executable, str(DB.parent / "seed_retail.py"), "--out", str(DB), "--seed", "42"], check=True)


def test_questions_load_and_gold_scores_perfect():
    qs = load_questions(5)
    schema = metrics.load_schema(DB)
    rows = [score(q, DB, schema, q["gold_sql"], set(), "answered", {}) for q in qs]
    assert all(r["passed"] for r in rows)
    assert not any(r["halluc_tables"] or r["halluc_columns"] for r in rows)


def test_wrong_and_broken_sql_fail_without_crashing():
    q = load_questions(1)[0]
    schema = metrics.load_schema(DB)
    wrong = score(q, DB, schema, "SELECT 0", set(), "answered", {})
    broken = score(q, DB, schema, "SELECT * FROM nope_table", set(), "answered", {})
    assert not wrong["passed"] and not broken["passed"] and broken["halluc_tables"]


def test_report_writes_json_and_markdown(tmp_path, monkeypatch):
    monkeypatch.setattr(report_mod, "REPORTS", tmp_path)
    qs = load_questions(3)
    schema = metrics.load_schema(DB)
    rows = [score(q, DB, schema, q["gold_sql"], set(), "answered", {}) for q in qs]
    rep = report_mod.write_report(rows, "offline")
    data = json.loads((tmp_path / "latest.json").read_text())
    assert data["summary"]["execution_accuracy"] == 1.0 and len(data["results"]) == 3 and rep["mode"] == "offline"
    assert "execution accuracy" in (tmp_path / "latest.md").read_text()


def test_offline_cli_end_to_end(tmp_path):
    env = {**os.environ, "EVALS_REPORT_DIR": str(tmp_path)}
    out = subprocess.run([sys.executable, "-m", "evals.run", "--offline", "--limit", "5"], cwd=BACKEND, env=env,
                         capture_output=True, text=True, timeout=120)
    assert out.returncode == 0 and "accuracy 100.0%" in out.stdout
    assert (tmp_path / "latest.json").exists()
