"""App store: models, repo functions, metrics."""
from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.config import Settings
from app.security import audit as audit_mod
from app.store import repo
from app.store.db import get_engine, init_db, session_scope
from app.store.models import Run, utcnow


@pytest.fixture()
def db(tmp_path):
    init_db(f"sqlite:///{tmp_path / 'app.db'}")
    yield
    get_engine().dispose()


def test_pragmas_and_rollback(db):
    with session_scope() as s:
        assert s.execute(text("PRAGMA foreign_keys")).scalar() == 1
        assert s.execute(text("PRAGMA journal_mode")).scalar() == "wal"
    with pytest.raises(RuntimeError), session_scope() as s:
        repo.create_user(s, "bob", "correct-horse-1")
        raise RuntimeError("boom")
    with session_scope() as s:
        assert repo.get_user_by_username(s, "bob") is None


def test_user_crud(db):
    with session_scope() as s:
        u = repo.create_user(s, "alice", "long-enough-pw", "analyst", ["orders"])
        assert u.password_hash != "long-enough-pw" and u.allowed_tables == ["orders"]
        with pytest.raises(ValueError):
            repo.create_user(s, "alice", "long-enough-pw")
        with pytest.raises(ValueError):
            repo.create_user(s, "short", "tiny")
        with pytest.raises(ValueError):
            repo.create_user(s, "x", "long-enough-pw", "root")
        repo.update_user(s, u.id, role="viewer", disabled=True, allowed_tables=None)
        got = repo.get_user(s, u.id)
        assert (got.role, got.disabled, got.allowed_tables) == ("viewer", True, None)
        with pytest.raises(ValueError):
            repo.update_user(s, u.id, id=5)
        assert len(repo.list_users(s)) == 1


def test_ensure_admin(db, tmp_path):
    cfg = Settings(var_dir=tmp_path)
    with session_scope() as s:
        pw = repo.ensure_admin(s, cfg)
        assert pw and len(pw) >= 10
        assert repo.ensure_admin(s, cfg) is None
    cfg2 = Settings(var_dir=tmp_path, admin_username="root", admin_password="configured-secret-1")
    with session_scope() as s:
        assert repo.ensure_admin(s, cfg2) is None  # admin already exists


def test_ensure_admin_configured_password(db, tmp_path):
    cfg = Settings(var_dir=tmp_path, admin_password="configured-secret-1")
    with session_scope() as s:
        assert repo.ensure_admin(s, cfg) is None
        assert repo.get_user_by_username(s, "admin").role == "admin"


def test_threads_ownership(db):
    with session_scope() as s:
        a = repo.create_user(s, "alice", "long-enough-pw")
        b = repo.create_user(s, "bobby", "long-enough-pw")
        t = repo.create_thread(s, a.id, "retail", "Hello")
        assert repo.get_thread(s, b.id, t.id) is None
        assert repo.rename_thread(s, b.id, t.id, "pwn") is None
        assert repo.delete_thread(s, b.id, t.id) is False
        assert repo.rename_thread(s, a.id, t.id, "Renamed").title == "Renamed"
        assert [x.id for x in repo.list_threads(s, a.id)] == [t.id]
        r = repo.start_run(s, a.id, "retail", "q?", thread_id=t.id)
        assert repo.delete_thread(s, a.id, t.id) is True
        s.expire_all()
        assert repo.get_run(s, r.id).thread_id is None  # run survives


def test_runs_feedback_and_metrics(db):
    with session_scope() as s:
        a = repo.create_user(s, "alice", "long-enough-pw")
        now = utcnow()
        for i, (status, lat) in enumerate([("ok", 100), ("ok", 200), ("ok", 300), ("error", 1000)]):
            r = repo.start_run(s, a.id, "retail", f"q{i}")
            repo.finish_run(s, r.id, status=status, latency_ms=lat, tokens_in=10, tokens_out=5, cost_usd=0.01,
                            intent="sql", models={"gen": "m1"})
        old = repo.start_run(s, a.id, "retail", "old")
        old.created_at = now - timedelta(hours=100)
        s.flush()
        with pytest.raises(ValueError):
            repo.finish_run(s, r.id, bogus=1)
        fb = repo.add_feedback(s, r.id, a.id, "up", "nice")
        assert fb.id
        with pytest.raises(ValueError):
            repo.add_feedback(s, r.id, a.id, "meh")
        m = repo.metrics_summary(s, hours=24)
        assert m["runs"] == 4 and m["success_rate"] == 0.75
        assert m["p50_ms"] in (200, 300) and m["p95_ms"] == 1000
        assert (m["tokens_in"], m["tokens_out"]) == (40, 20)
        assert m["by_status"] == {"ok": 3, "error": 1} and m["by_model"] == {"m1": 4}
        assert m["by_intent"] == {"sql": 4}
        assert sum(b["runs"] for b in m["timeline"]) == 4
        assert sum(b["errors"] for b in m["timeline"]) == 1
        assert len(repo.list_runs(s, a.id, limit=2)) == 2
        assert len(repo.list_runs(s, None, limit=100)) == 5


def test_empty_metrics(db):
    with session_scope() as s:
        m = repo.metrics_summary(s)
        assert m["runs"] == 0 and m["p95_ms"] == 0 and m["timeline"] == []


def test_fk_enforced(db):
    with pytest.raises(IntegrityError), session_scope() as s:
        s.add(Run(id="r1", user_id=999, datasource_id="x"))


# audit
def test_audit_chain(db):
    with session_scope() as s:
        u = repo.create_user(s, "alice", "long-enough-pw")
        for i in range(4):
            audit_mod.audit(s, f"act{i}", user=u, target="t", detail={"n": i, "password": "hunter2hunter2",
                                                                       "nested": {"api_token": "abc", "ok": 1}})
        audit_mod.audit(s, "anon", ip="1.2.3.4")
    with session_scope() as s:
        ev = audit_mod.list_audit(s, 10)
        assert len(ev) == 5 and ev[-1].detail["password"] == "[redacted]"
        assert ev[-1].detail["nested"] == {"api_token": "[redacted]", "ok": 1}
        assert "hunter2" not in str(ev[-1].detail)
        assert [e.action for e in audit_mod.list_audit(s, 10, "anon")] == ["anon"]
        assert audit_mod.verify_chain(s) == (True, None)


@pytest.mark.parametrize("attack", ["edit", "delete_mid", "delete_tail", "forge_hash"])
def test_audit_tamper_detected(db, attack):
    with session_scope() as s:
        for i in range(5):
            audit_mod.audit(s, f"a{i}", detail={"i": i})
    with session_scope() as s:
        if attack == "edit":
            s.execute(text("UPDATE audit_events SET target='evil' WHERE id=3"))
        elif attack == "delete_mid":
            s.execute(text("DELETE FROM audit_events WHERE id=3"))
        elif attack == "delete_tail":
            s.execute(text("DELETE FROM audit_events WHERE id=5"))
        else:
            s.execute(text("UPDATE audit_events SET action='x', hash=prev_hash WHERE id=2"))
    with session_scope() as s:
        ok, broken = audit_mod.verify_chain(s)
        assert not ok and broken is not None


