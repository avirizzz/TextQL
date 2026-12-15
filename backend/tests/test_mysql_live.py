"""Live MySQL integration; skipped unless MYSQL_URL is set (env or backend/.env)."""
import os
import re
from pathlib import Path

import pytest

from app.config import Settings
from app.db.connection import get_engine
from app.db.factory import make_manager
from app.db.introspect import get_schema
from app.db.mysql_sandbox import MysqlSandboxManager
from app.db.sandbox import SandboxManager
from app.multimodal.documents import import_table
from app.tools.sql_exec import SqlSafetyError, execute_write


def _url() -> str | None:
    if os.environ.get("MYSQL_URL"):
        return os.environ["MYSQL_URL"]
    env = Path(__file__).resolve().parents[1] / ".env"
    m = re.search(r"^MYSQL_URL=(.+)$", env.read_text(), re.M) if env.exists() else None
    return m.group(1).strip() if m else None


URL = _url()
pytestmark = pytest.mark.skipif(not URL, reason="MYSQL_URL not set")


@pytest.fixture
def mgr(tmp_path: Path):
    s = Settings()
    m = MysqlSandboxManager(tmp_path, s.templates_dir, URL, 5, s.max_sandbox_mb)
    created: list[str] = []
    orig = m.create

    def tracked(*a, **k):
        info = orig(*a, **k)
        created.append(info.id)
        return info

    m.create = tracked  # type: ignore[method-assign]
    yield m
    for sid in created:
        try:
            m.delete(sid)
        except Exception:  # noqa: BLE001
            pass


def test_factory_picks_manager(tmp_path: Path) -> None:
    on = make_manager(Settings(mysql_url=URL), tmp_path / "w", max_per_user=3)
    off = make_manager(Settings(mysql_url=None), tmp_path / "w", max_per_user=3)
    assert isinstance(on, MysqlSandboxManager) and on.dialect == "mysql"
    assert type(off) is SandboxManager and off.dialect == "sqlite"


def test_lifecycle_write_and_import(mgr: MysqlSandboxManager) -> None:
    info = mgr.create("pytest", "Live Probe", "starter")
    assert info.tables > 0
    ro = get_engine(mgr.db_url(info.id))
    rw = get_engine(mgr.db_url(info.id), readonly=False)
    schema = get_schema(ro)
    assert {t.name for t in schema}
    with pytest.raises(SqlSafetyError):
        execute_write(ro, "DELETE FROM x", schema)  # read-only engine refused
    snap = mgr.snapshot(info.id, "before")
    assert import_table(rw, "imported", ["a", "b"], [[1, "x"], [2, "y"]]) == 2
    res = execute_write(rw, "INSERT INTO imported (a, b) VALUES (3, 'z')", get_schema(rw))
    assert res.rows_affected == 1
    mgr.restore(info.id, snap.id)
    assert "imported" not in {t.name for t in get_schema(get_engine(mgr.db_url(info.id)))}
    assert "CREATE TABLE" in mgr.export_sql(info.id)
    mgr.delete(info.id)
    assert all(i.id != info.id for i in mgr.list())


def test_check_script_dry_run(mgr: MysqlSandboxManager) -> None:
    mgr.check_script("CREATE TABLE ok_t(id INTEGER PRIMARY KEY, n TEXT UNIQUE);")
    with pytest.raises(Exception):  # noqa: B017, PT011
        mgr.check_script("CREATE TABLE bad(")
