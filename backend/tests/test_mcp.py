import json

import pytest

from app import config as cfg
from app.bootstrap import build_container
from app.mcp.context import McpContext, load_user
from app.mcp.server import build_server
from app.store.db import session_scope
from app.store.repo import ensure_admin

PW = "mcp-test-password"


@pytest.fixture
def server(tmp_path):
    settings = cfg.Settings(_env_file=None, admin_password=PW, groq_api_key=None,
                            var_dir=tmp_path / "var", enterprise_workspaces=True)
    settings.var_dir.mkdir()
    c = build_container(settings, use_embeddings=False, enterprise_workspaces=True)
    with session_scope() as s:
        ensure_admin(s, settings)
    user = load_user(settings.admin_username)
    assert user.role == "viewer"  # capped even for an admin account
    x = McpContext(c, user)
    ws = {d.name: d.id for d in c.registry.list(user)}
    return build_server(x, with_agent=False), ws, x


async def call(server, name, **args):
    out = await server.call_tool(name, args)
    return out


async def test_only_propose_tool_can_write(server):
    srv, _, _ = server
    tools = await srv.list_tools()
    names = {t.name for t in tools}
    assert {"list_workspaces", "run_query", "ask_textql", "get_schema"} <= names
    assert not names & {"apply_write", "execute_write", "run_write"}
    assert {t.name for t in tools if not t.annotations.read_only_hint} == {"propose_write", "propose_dummy_data"}


async def test_query_and_guard(server):
    srv, ws, _ = server
    ds = ws["Client Operations"]
    res = await call(srv, "run_query", workspace_id=ds, sql="select count(*) as n from work_orders")
    assert "| n |" in json.dumps(res, default=str) and "row(s)" in json.dumps(res, default=str)
    with pytest.raises(Exception, match="refused"):
        await call(srv, "run_query", workspace_id=ds, sql="delete from work_orders")
    with pytest.raises(Exception, match="refused|unknown|access"):
        await call(srv, "run_query", workspace_id=ds, sql="select * from employee_agent_passkeys")


async def test_schema_hides_protected_tables_and_audits(server):
    srv, ws, _x = server
    text = json.dumps(await call(srv, "get_schema", workspace_id=ws["Workforce Management"]), default=str)
    assert "employee_agent_passkeys" not in text and "critical_action_approvals" not in text
    from sqlalchemy import select

    from app.security.audit import AuditEvent
    with session_scope() as s:
        actions = set(s.scalars(select(AuditEvent.action)))
    assert "mcp.get_schema" in actions


async def test_unknown_workspace_and_agent_unavailable(server):
    srv, ws, _ = server
    with pytest.raises(Exception, match="unknown workspace"):
        await call(srv, "get_schema", workspace_id="nope")
    with pytest.raises(Exception, match="agent unavailable"):
        await call(srv, "ask_textql", workspace_id=ws["Client Operations"], question="how many orders?")


async def test_propose_write_needs_human_approval(server):
    from app.mcp import proposals
    srv, ws, x = server
    ds = ws["Client Operations"]
    sql = "update work_orders set status='complete' where id=1"
    with pytest.raises(Exception, match="not a write|refused|guard|read-only"):
        await call(srv, "propose_write", workspace_id=ds, sql="select 1")  # not a write
    with pytest.raises(Exception, match="security|refused|guard"):
        await call(srv, "propose_write", workspace_id=ds, sql="delete from employee_agent_passkeys where 1=1")
    out = await call(srv, "propose_write", workspace_id=ds, sql=sql, reason="close it")
    pid = json.dumps(out, default=str)
    assert "pending" in pid and "Not applied" in pid
    row = next(p for p in proposals.list_all() if p["status"] == "pending")
    assert row["proposer"] == x.user.username
    human = x.user.model_copy(update={"role": "admin"})
    done = proposals.approve(x.c, row["id"], human)
    assert done["status"] == "applied" and done["decided_by"] == human.username
    with pytest.raises(proposals.ProposalError):
        proposals.approve(x.c, row["id"], human)  # single use


async def test_propose_dummy_data_is_gated_and_scoped(server):
    from app.mcp import proposals
    srv, ws, x = server
    ds = ws["Client Operations"]
    with pytest.raises(Exception, match="protected|unknown"):
        await call(srv, "propose_dummy_data", workspace_id=ds, table="employee_agent_passkeys", rows=3)
    with pytest.raises(Exception, match="unknown table"):
        await call(srv, "propose_dummy_data", workspace_id=ds, table="nope", rows=3)
    out = await call(srv, "propose_dummy_data", workspace_id=ds, table="work_orders", rows=5)
    assert "pending" in json.dumps(out, default=str)
    row = next(p for p in proposals.list_all() if p["status"] == "pending")
    assert row["proposer"] == x.user.username and "INSERT" in json.dumps(row["statements"]).upper()


async def test_tool_calls_are_recorded_as_studio_traces(server):
    srv, ws, x = server
    wid = next(iter(ws.values()))
    await call(srv, "run_query", workspace_id=wid, sql="select 1 as n")
    with pytest.raises(Exception, match="refused"):
        await call(srv, "run_query", workspace_id=wid, sql="drop table employees")
    files = list((x.c.settings.var_dir / "traces").glob("*.json"))
    runs = [json.loads(f.read_text()) for f in files]
    assert sorted(r["status"] for r in runs) == ["error", "ok"]
    ok = next(r for r in runs if r["status"] == "ok")
    assert ok["user"] and ok["question"].startswith("MCP run_query")
    assert {s["component"] for s in ok["steps"]} >= {"api", "guard", "database", "answer"}
