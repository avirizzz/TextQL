"""MemoryService tests on a temp SqliteStore."""
from __future__ import annotations

from datetime import UTC
from pathlib import Path

import pytest

from app.memory.store import Episode, MemoryService, UserPrefs, open_store


@pytest.fixture()
def mem(tmp_path: Path) -> MemoryService:
    return MemoryService(open_store(tmp_path / "sub" / "memory.db"))


def test_prefs_default_roundtrip_and_trim(mem: MemoryService) -> None:
    assert mem.get_prefs(1) == UserPrefs()
    mem.set_prefs(1, UserPrefs(verbosity="brief", chart_preference="bar", custom_instructions="x" * 900))
    p = mem.get_prefs(1)
    assert p.verbosity == "brief" and p.chart_preference == "bar" and len(p.custom_instructions) == 500
    assert mem.get_prefs(2) == UserPrefs()


def test_facts_recall_list_forget(mem: MemoryService) -> None:
    k1 = mem.remember_fact(1, "I work in the EMEA region sales team")
    mem.remember_fact(1, "My fiscal year starts in April")
    mem.remember_fact(2, "Other user's secret fact about EMEA")
    assert mem.recall_facts(1, "fiscal year")[0].startswith("My fiscal")
    assert all("Other user" not in f for f in mem.recall_facts(1, "EMEA"))
    assert [f["text"] for f in mem.list_facts(1)][0].startswith("I work")
    mem.forget_fact(1, k1)
    assert len(mem.list_facts(1)) == 1


def test_episodes_recall_and_cap(mem: MemoryService, monkeypatch: pytest.MonkeyPatch) -> None:
    from datetime import datetime

    ts = datetime.now(UTC)
    mem.record_episode("ds", Episode(question="top customers by revenue", sql="SELECT 1", success=True, ts=ts))
    mem.record_episode("ds", Episode(question="employee headcount", success=False, error="no such table", ts=ts))
    mem.record_episode("other", Episode(question="top customers", success=True, ts=ts))
    eps = mem.recall_episodes("ds", "best customers revenue")
    assert eps[0].question.startswith("top customers") and eps[0].sql == "SELECT 1"
    assert mem.recall_episodes("ds", "zzzz") == []

    monkeypatch.setattr("app.memory.store.MAX_EPISODES", 5)
    for i in range(8):
        mem.record_episode("capped", Episode(question=f"question number {i}", success=True, ts=ts))
    kept = {e.question for e in mem.recall_episodes("capped", "question number", k=50)}
    assert len(kept) == 5 and "question number 7" in kept and "question number 0" not in kept


def test_procedures(mem: MemoryService, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.memory.store.MAX_PROCEDURES", 3)
    for i in range(5):
        mem.add_procedure("ds", f"rule {i}")
    mem.add_procedure("ds", "rule 4")  # duplicate ignored
    assert mem.get_procedures("ds") == ["rule 4", "rule 3", "rule 2"]
    assert mem.get_procedures("ds", k=1) == ["rule 4"]
    assert mem.get_procedures("none") == []


def test_persists_across_reopen(tmp_path: Path) -> None:
    path = tmp_path / "m.db"
    MemoryService(open_store(path)).remember_fact(1, "likes bar charts")
    assert MemoryService(open_store(path)).recall_facts(1, "bar charts") == ["likes bar charts"]
