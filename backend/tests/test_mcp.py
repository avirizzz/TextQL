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


async def test_tools_listed_are_read_only(server):
    srv, _, _ = server
    tools = await srv.list_tools()
    names = {t.name for t in tools}
    assert {"list_workspaces", "run_query", "ask_textql", "get_schema"} <= names
    assert not names & {"apply_write", "execute_write", "run_write"}
    assert all(t.annotations and t.annotations.read_only_hint for t in tools)


async def test_query_and_guard(server):
    srv, ws, _ = server
    ds = ws["Client Operations"]
    res = await call(srv, "run_query", workspace_id=ds, sql="select count(*) as n from work_orders")
    assert "n" in json.dumps(res, default=str)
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
