import json

from app.core.types import UserCtx
from app.db.connection import sqlite_url
from app.db.registry import DatasourceRegistry
from app.retrieval.models import TableHit
from app.tools.agent_tools import ToolContext, build_tools


class FakeRetriever:
    def search_tables(self, ds_id, question, k=20, allowed_tables=None):
        return [TableHit(table="sales", score=1.0)]

    def lookup_glossary(self, query, k=3):
        return []

    def find_similar_queries(self, ds_id, question, k=3):
        return []


def make_ctx(database, settings, role="analyst", allowed=None, **kw):
    reg = DatasourceRegistry({"shop": ("Shop", sqlite_url(database), "")}, lambda _: None, lambda _: [])
    user = UserCtx(id=1, username="u", role=role, allowed_tables=allowed)
    return ToolContext(user=user, ds_id="shop", registry=reg, retriever=FakeRetriever(), settings=settings,
                       question="sales by shop", **kw)


def by_name(tools):
    return {t.name: t for t in tools}


def test_tool_set_and_flow(database, b2_settings):
    ctx = make_ctx(database, b2_settings)
    tools = by_name(build_tools(ctx))
    assert {"run_sql", "make_chart", "compute", "web_search", "fetch_page"} <= set(tools)
    assert "shell" not in tools
    assert all(t.description for t in tools.values())
    out = json.loads(tools["run_sql"].invoke({"sql": "SELECT shop_id, SUM(amount) AS total FROM sales GROUP BY 1"}))
    assert out["columns"] == ["shop_id", "total"] and out["row_count"] == 2
    assert json.loads(tools["make_chart"].invoke({}))["type"] in ("bar", "scatter")
    c = json.loads(tools["compute"].invoke({"sql": "SELECT SUM(total) AS t FROM result"}))
    assert c["rows"] == [[45.5]]
    assert json.loads(tools["compute"].invoke({"expression": "2*3"}))["value"] == 6.0
    schema = json.loads(tools["get_schema"].invoke({"tables": ["sales"]}))
    assert schema[0]["table"] == "sales" and "shop_id->shops.id" in schema[0]["fks"]
    assert json.loads(tools["search_tables"].invoke({"question": "x"}))[0]["table"] == "sales"
    assert json.loads(tools["validate_sql"].invoke({"sql": "SELECT 1 FROM nope"}))["ok"] is False
    assert "steps" in json.loads(tools["explain_sql"].invoke({"sql": "SELECT * FROM sales"}))


def test_errors_and_acl(database, b2_settings):
    ctx = make_ctx(database, b2_settings, allowed=["shops"])
    tools = by_name(build_tools(ctx))
    for sql in ("DELETE FROM shops", "SELECT * FROM sales", "SELECT * FROM private_notes"):
        assert "error" in json.loads(tools["run_sql"].invoke({"sql": sql}))
    assert "error" in json.loads(tools["make_chart"].invoke({}))  # nothing run yet


def test_output_capped(database, b2_settings):
    ctx = make_ctx(database, b2_settings)
    run = by_name(build_tools(ctx))["run_sql"]
    sql = ("WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i < 900) "
           "SELECT i, 'padding-text-padding-text' AS t FROM n")
    out = run.invoke({"sql": sql})
    assert len(out) <= 4000 and json.loads(out)["truncated"] is True


def test_shell_and_web_gating(database, b2_settings):
    async def runner(cmd: str) -> str:
        return "ok " + cmd

    assert "shell" in by_name(build_tools(make_ctx(database, b2_settings, shell_runner=runner)))
    assert "shell" not in by_name(build_tools(make_ctx(database, b2_settings, "viewer", shell_runner=runner)))
    off = b2_settings.model_copy(update={"web_access_enabled": False})
    names = by_name(build_tools(make_ctx(database, off)))
    assert "web_search" not in names and "fetch_page" not in names


async def test_shell_runs(database, b2_settings):
    async def runner(cmd: str) -> str:
        return "ok " + cmd

    shell = by_name(build_tools(make_ctx(database, b2_settings, shell_runner=runner)))["shell"]
    out = json.loads(await shell.ainvoke({"command": "ls"}))
    assert "ok ls" in out["output"] and "<untrusted:shell>" in out["output"]


def test_schema_focus_and_preview_tools(database, b2_settings, monkeypatch):
    events = []
    monkeypatch.setattr("app.tools.agent_tools.emit_event", lambda t, **d: events.append((t, d)))
    tools = by_name(build_tools(make_ctx(database, b2_settings)))
    out = json.loads(tools["show_on_schema"].invoke(
        {"tables": ["sales", "ghost"], "reason": "Sales live here", "columns": {"sales": ["amount", "nope"]}}))
    assert out["shown"] == ["sales"] and out["unknown"] == ["ghost"]
    kind, data = events[-1]
    assert kind == "schema" and data["mode"] == "focus" and data["columns"] == {"sales": ["amount"]}

    prev = json.loads(tools["preview_schema_change"].invoke({"sql": "ALTER TABLE sales ADD COLUMN note TEXT"}))
    assert prev["changes"] == ["Add column note to sales"]
    kind, data = events[-1]
    assert data["mode"] == "preview" and data["changes"][0]["op"] == "add_column"
