import re
from pathlib import Path

import pytest

from app.bootstrap import build_container
from app.config import Settings
from app.core.types import UserCtx
from app.db import connection
from app.shell import ShellSession
from app.tools import sql_exec

ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


@pytest.fixture
def box(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    settings = Settings(var_dir=tmp_path / "var")
    for d in (settings.var_dir, settings.sandboxes_dir):
        d.mkdir(parents=True, exist_ok=True)
    for mod in (connection, sql_exec):
        monkeypatch.setattr(mod, "get_settings", lambda: settings)
    monkeypatch.setattr("app.db.introspect.get_settings", lambda: settings)
    c = build_container(settings, use_embeddings=False)
    user = UserCtx(id=1, username="analyst", role="analyst")
    audits: list[tuple[str, dict]] = []

    def make(role: str = "analyst", ds_id: str | None = None) -> ShellSession:
        u = user.model_copy(update={"role": role})
        return ShellSession(u, c.registry, c.sandboxes, None, ds_id, on_audit=lambda a, d: audits.append((a, d)),
                            settings=settings)

    return c, make, audits


def leaf_table(c, sb_id: str, user: UserCtx) -> str:
    schema = c.registry.schema(sb_id, user)[0]
    refd = {k.ref_table for t in schema for k in t.foreign_keys}
    return next(t.name for t in schema if t.name not in refd)


async def run(s: ShellSession, *lines: str) -> str:
    out = []
    for ln in lines:
        out += [chunk async for chunk in s.handle(ln)]
    return ANSI.sub("", "".join(out))


async def test_ssh_flow(box):
    _, make, audits = box
    s = make()
    assert "textql" in ANSI.sub("", s.prompt())
    out = await run(s, "ssh analyst@retail")
    assert "Opening TextQL database console" in out and "Authorized as" in out and "read-only" in out and "tables     : 18" in out
    assert ANSI.sub("", s.prompt()) == "analyst@retail:sqlite> "
    assert "Connection to retail closed" in await run(s, "exit")
    assert ANSI.sub("", s.prompt()).startswith("textql:~$")
    assert "Could not resolve hostname nope" in await run(s, "ssh analyst@nope")
    assert "retail" in await run(s, "ls")
    assert any(a == "shell.ssh" for a, _ in audits) and any(a == "shell.command" for a, _ in audits)
    assert "logout" in await run(s, "logout") and s.closed


async def test_sql_render_and_multiline(box):
    _, make, _ = box
    s = make(ds_id="retail")
    out = await run(s, "select code,", "name from regions")
    assert out == "" and ANSI.sub("", s.prompt()) == "...> "
    out = await run(s, "order by code;")
    assert "┌" in out and "North" in out and "(4 rows)" in out
    assert "NULL" in await run(s, "select NULL as x;")
    await run(s, ".timer on")
    assert "Time:" in await run(s, "select 1 as one;")
    await run(s, ".mode csv")
    assert "code,name" in await run(s, "select code,name from regions order by code;")
    await run(s, ".mode table", "\\x")
    assert "RECORD 1" in await run(s, "select code from regions;")
    # color output carries ANSI, errors have hints
    raw = "".join([c async for c in s.handle("select * from nope;")])
    assert "\x1b[31m" in raw and "HINT" in raw
    assert "\x1b[2J" in "".join([c async for c in s.handle("clear")])


async def test_meta_commands(box):
    _, make, _ = box
    s = make(ds_id="retail")
    assert "orders" in await run(s, ".tables")
    assert "customer_id" in await run(s, ".schema orders")
    assert "no such table" in await run(s, "\\d bogus")
    assert "analyst" in await run(s, "whoami") and "command" in await run(s, "help")
    assert "whoami" in await run(s, "history")
    assert "Manual mode" in await run(s, "ask how many orders?")
    assert "unknown command" in await run(s, ".bogus")
    assert "too long" in await run(s, "x" * 4001)
    assert "SELECT" in await run(s, ".transpile postgres select 1 as a")


async def test_primary_write_refused(box):
    c, make, _ = box
    s = make(ds_id="retail")
    out = await run(s, "delete from orders;")
    assert "read-only primary" in out and "sandbox" in out and s.pending is None


async def test_sandbox_write_yes_and_no(box):
    c, make, audits = box
    sb = c.sandboxes.create("analyst", "play", "starter")
    s = make(ds_id=sb.id)
    table = leaf_table(c, sb.id, s.user)
    out = await run(s, f"delete from {table};")
    assert "Type 'yes' to apply" in out and "WARNING" in out and s.pending
    assert "Cancelled" in await run(s, "no")
    engine = c.registry.engine(sb.id, s.user)
    before = engine.connect().exec_driver_sql(f"select count(*) from {table}").scalar()
    assert before and "Type 'yes'" in await run(s, f"delete from {table};")
    out = await run(s, "yes")
    assert "OK:" in out and "Snapshot" in out
    after = c.registry.engine(sb.id, s.user).connect().exec_driver_sql(f"select count(*) from {table}").scalar()
    assert after == 0 and len(c.sandboxes.get(sb.id).snapshots) == 1
    assert any(a == "shell.write_applied" for a, _ in audits)
    snap = c.sandboxes.get(sb.id).snapshots[0].id
    assert "Type 'yes'" in await run(s, f"restore {snap}")
    assert "Restored" in await run(s, "yes")
    n = c.registry.engine(sb.id, s.user).connect().exec_driver_sql(f"select count(*) from {table}").scalar()
    assert n == before


async def test_viewer_cannot_write(box):
    c, make, _ = box
    sb = c.sandboxes.create("analyst", "play", "starter")
    s = make("viewer")
    await run(s, f"ssh {sb.id}")
    assert s.ds is not None
    out = await run(s, f"delete from {leaf_table(c, sb.id, s.user)} where 1=1;")
    assert "not allowed to write" in out and s.pending is None


async def test_run_command_never_writes(box):
    c, make, _ = box
    sb = c.sandboxes.create("analyst", "play", "starter")
    s = make(ds_id=sb.id)
    table = leaf_table(c, sb.id, s.user)
    out = await s.run_command(f"delete from {table}")
    assert "NOT EXECUTED" in out and "\x1b" not in out
    assert c.registry.engine(sb.id, s.user).connect().exec_driver_sql(f"select count(*) from {table}").scalar() > 0
    assert s.pending is None
    res = await make(ds_id="retail").run_command("select count(*) as n from regions")
    assert "│" in res and "4" in res and "\x1b" not in res
    assert "read-only" in await make(ds_id="retail").run_command("drop table orders")


async def test_ask_streams_agent(box):
    from app.agent.events import ev

    _, make, _ = box

    class Agent:
        async def shell_ask(self, user, ds_id, question, **_):
            for e in (ev("node", node="plan", status="start"), ev("sql", sql="SELECT 1"),
                      ev("answer", text="It is one.")):
                yield e

    s = make(ds_id="retail")
    s.agent = Agent()
    out = await run(s, "ask what?")
    assert "plan" in out and "SELECT 1" in out and "It is one." in out


async def test_ask_change_waits_for_yes(box):
    from app.agent.events import ev

    c, make, _ = box
    sb = c.sandboxes.create("analyst", "t", "starter")

    class Agent:
        async def shell_ask(self, user, ds_id, question, **_):
            yield ev("answer", text="Proposed.", proposal=True, sql="ALTER TABLE stores ADD COLUMN manager TEXT")

    s = make(ds_id=sb.id)
    s.agent = Agent()
    out = await run(s, "ask add a manager column to stores")
    assert "Type 'yes' to apply" in out
    cols = lambda: [c_.name for t in c.registry.schema(sb.id, s.user, refresh=True)[0] if t.name == "stores" for c_ in t.columns]  # noqa: E731
    assert "manager" not in cols()
    await run(s, "yes")
    assert "manager" in cols()


async def test_plain_english_goes_to_agent_without_ask(box):
    from app.agent.events import ev

    _, make, _ = box
    asked = []

    class Agent:
        async def shell_ask(self, user, ds_id, question, **_):
            asked.append(question)
            yield ev("answer", text="Done.")

    s = make(ds_id="retail")
    s.agent = Agent()
    await run(s, "update the status of order 5 to shipped", "show me the top customers")
    assert asked == ["update the status of order 5 to shipped", "show me the top customers"]
    out = await run(s, "SELECT 1 AS one;")
    assert "one" in out and len(asked) == 2  # real SQL still runs as SQL


async def test_restore_undoes_a_write_but_keeps_security_tables(tmp_path):
    import sqlite3

    from app.db.sandbox import SandboxManager

    templates = Path(__file__).resolve().parents[2] / "data" / "templates"
    manager = SandboxManager(tmp_path / "ws", templates, 5, 200)
    sid = manager.create("ana", "Workforce", "workforce").id
    snap = manager.snapshot(sid, "before")
    db = sqlite3.connect(manager.db_path(sid))
    name = db.execute("SELECT full_name FROM employees WHERE id=1").fetchone()[0]
    db.execute("UPDATE employees SET full_name='Changed' WHERE id=1")
    db.execute("INSERT INTO employee_agent_passkeys (employee_id, key_fingerprint, issued_at) VALUES (1,'fp-new','now')"
               " ON CONFLICT(employee_id) DO UPDATE SET key_fingerprint='fp-new'")
    db.commit()
    db.close()
    manager.restore(sid, snap.id)
    db = sqlite3.connect(manager.db_path(sid))
    assert db.execute("SELECT full_name FROM employees WHERE id=1").fetchone()[0] == name
    assert db.execute("SELECT key_fingerprint FROM employee_agent_passkeys WHERE employee_id=1").fetchone()[0] == "fp-new"
    db.close()
