from __future__ import annotations

import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import pytest

from app.config import REPO_DIR
from app.db import sandbox
from app.db.sandbox import SandboxError, SandboxManager
from app.db.sqlite_safety import set_deadline

TEMPLATES = REPO_DIR / "data" / "templates"


@pytest.fixture
def manager(tmp_path: Path) -> SandboxManager:
    return SandboxManager(tmp_path / "sandboxes ?#%", TEMPLATES)


def test_all_templates_build(manager: SandboxManager) -> None:
    templates = manager.list_templates()
    expected = {"starter": 6, "school": 5, "saas_metrics": 5, "inventory_iot": 5, "blank": 0, "workforce": 15, "client_ops": 14}
    assert {template.id for template in templates} == set(expected)
    for template in templates:
        assert template.name and template.description and template.icon
        info = manager.create("analyst", template.name, template.id)
        assert info.template == template.id and info.tables == expected[template.id]
        db_path = manager.db_path(info.id)
        assert info.size_bytes == db_path.stat().st_size > 0
        with closing(sqlite3.connect(db_path)) as db:
            assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert len(manager.list("analyst")) == len(templates)


def test_lifecycle_and_owner_filter(manager: SandboxManager) -> None:
    first = manager.create("alice", "A/B_2026 !!")
    second = manager.create("bob", "A/B_2026 !!", "blank")
    assert re.fullmatch(r"sbx-a-b-2026-[0-9a-f]{6}", first.id)
    assert first.id != second.id
    reopened = SandboxManager(manager.root, TEMPLATES)
    assert reopened.get(first.id) == first
    assert reopened.list("alice") == [first]
    assert {item.id for item in reopened.list()} == {first.id, second.id}
    reopened.delete(first.id)
    with pytest.raises(SandboxError):
        reopened.get(first.id)
    with pytest.raises(SandboxError, match="Unknown sandbox template"):
        manager.create("alice", "Unknown", "../starter")
    assert reopened.list() == [second]


@pytest.mark.parametrize("invalid", ["../../outside", "/tmp", "sbx-ok-abcdef/../", "sbx-ok-abcdef\n", "sbx-X-ab1234"])
def test_invalid_ids(manager: SandboxManager, invalid: str) -> None:
    for operation in (manager.get, manager.db_path, manager.snapshot, manager.delete, manager.export_sql):
        with pytest.raises(SandboxError, match="Invalid sandbox ID"):
            operation(invalid)
    with pytest.raises(SandboxError, match="Invalid sandbox ID"):
        manager.restore(invalid, "a" * 12)


def test_path_symlinks_and_snapshot_ids(manager: SandboxManager, tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "db.sqlite").touch()
    fake_id = "sbx-escape-012345"
    (manager.root / fake_id).symlink_to(outside, target_is_directory=True)
    with pytest.raises(SandboxError):
        manager.delete(fake_id)
    assert (outside / "db.sqlite").exists()
    info = manager.create("alice", "Test", "blank")
    with pytest.raises(SandboxError, match="Invalid snapshot ID"):
        manager.restore(info.id, "../../db")
    snapshots = manager.db_path(info.id).parent / "snapshots"
    snapshots.rmdir()
    snapshots.symlink_to(outside, target_is_directory=True)
    with pytest.raises(SandboxError):
        manager.snapshot(info.id)
    db = manager.db_path(info.id)
    db.unlink()
    db.symlink_to(outside / "db.sqlite")
    with pytest.raises(SandboxError):
        manager.db_path(info.id)


def test_snapshot_restore_clone_and_export(manager: SandboxManager) -> None:
    info = manager.create_from_sql("alice", "Test", "CREATE TABLE demo (value TEXT); INSERT INTO demo VALUES ('old');")
    db_path = manager.db_path(info.id)
    with closing(sqlite3.connect(db_path)) as db:
        assert db.execute("PRAGMA journal_mode = WAL").fetchone() == ("wal",)
        db.execute("INSERT INTO demo VALUES ('wal')")
        db.commit()
        clone = manager.clone_db("bob", "Clone", db_path)
        snap = manager.snapshot(info.id, "Before edit")
        assert snap.label == "Before edit" and snap.size_bytes > 0
        assert manager.get(info.id).snapshots == [snap]
        db.executescript("DELETE FROM demo; CREATE TABLE scratch (id INT);")
        assert manager.get(info.id).tables == 2
        manager.restore(info.id, snap.id)
        assert db.execute("SELECT value FROM demo ORDER BY value").fetchall() == [("old",), ("wal",)]
        assert manager.get(info.id).tables == 1
    imported = manager.create_from_sql("alice", "Imported", manager.export_sql(info.id))
    for db_info in (clone, imported):
        with closing(sqlite3.connect(manager.db_path(db_info.id))) as db:
            assert db.execute("SELECT value FROM demo ORDER BY value").fetchall() == [("old",), ("wal",)]


def test_count_limits_across_managers(tmp_path: Path) -> None:
    root = tmp_path / "sandboxes"
    managers = [SandboxManager(root, TEMPLATES, max_per_user=1) for _ in range(2)]

    def create(instance: SandboxManager) -> bool:
        try:
            instance.create("alice", "Test", "blank")
        except SandboxError as exc:
            assert "count limit" in str(exc)
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(create, managers)) == [False, True]
    assert managers[0].create("bob", "B", "blank").owner == "bob"
    alice, = managers[0].list("alice")
    managers[0].delete(alice.id)
    assert create(managers[1])


def test_size_limits_and_cleanup(tmp_path: Path) -> None:
    manager = SandboxManager(tmp_path / "sandboxes", TEMPLATES, max_mb=1)
    sql = "CREATE TABLE blobs (payload BLOB); INSERT INTO blobs VALUES (zeroblob(2000000));"
    with pytest.raises(SandboxError, match="size limit"):
        manager.create_from_sql("alice", "Oversized", sql)
    source = tmp_path / "large.sqlite"
    with closing(sqlite3.connect(source)) as db:
        db.executescript(sql)
    with pytest.raises(SandboxError, match="size limit"):
        manager.clone_db("alice", "Oversized", source)
    assert list(manager.root.iterdir()) == []
    info = manager.create("alice", "Test", "blank")
    db_path = manager.db_path(info.id)
    with closing(sqlite3.connect(db_path)) as db:
        db.executescript(sql)
    with pytest.raises(SandboxError, match="size limit"):
        manager.snapshot(info.id)
    assert manager.get(info.id).snapshots == []
    assert list((db_path.parent / "snapshots").iterdir()) == []


def test_guarded_scripts_discard_partial_writes(manager: SandboxManager) -> None:
    with pytest.raises(SandboxError):
        manager.create_from_sql("alice", "Guarded", "CREATE TABLE test (id INT); PRAGMA writable_schema = ON;")
    assert list(manager.root.iterdir()) == []
    with pytest.raises(SandboxError, match="transaction open"):
        manager.create_from_sql("alice", "Incomplete", "BEGIN; CREATE TABLE test (id INT);")
    assert list(manager.root.iterdir()) == []


def test_script_deadline(manager: SandboxManager, monkeypatch: pytest.MonkeyPatch) -> None:
    def immediate(conn: sqlite3.Connection, timeout_s: float | None) -> None:
        assert timeout_s == 30
        set_deadline(conn, 0)

    monkeypatch.setattr(sandbox, "set_deadline", immediate)
    with pytest.raises(SandboxError, match="interrupted"):
        manager.create_from_sql("alice", "Timed out", """
            WITH RECURSIVE series(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM series WHERE n < 1000000)
            SELECT sum(n) FROM series;
        """)
    assert list(manager.root.iterdir()) == []
