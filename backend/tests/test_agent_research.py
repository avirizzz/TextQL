# ruff: noqa: F811 - the env fixture is shared with the end-to-end tests
"""The research agent picks tools, stays read-only, and can't be steered into leaking through URLs."""
import json

from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from app.agent.deps import AgentDeps
from app.agent.service import AgentService
from app.store.db import session_scope
from app.tools import web
from app.tools.link_guard import safe_markdown
from tests.test_agent_db_ops import by, env, run, thread  # noqa: F401

ROUTE = AIMessage(content=json.dumps({"intent": "research", "confidence": 0.9}))


class ToolModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        object.__setattr__(self, "offered", [t.name for t in tools])
        return self


def call(name, **args):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"c-{name}-{len(str(args))}"}])


def research_service(c, *messages):
    model = ToolModel(responses=list(messages))
    deps = AgentDeps(settings=c.settings, registry=c.registry, retriever=c.retriever, memory=c.memory,
                     sandboxes=c.sandboxes, docs=c.docs, session_factory=session_scope)
    return AgentService(deps, InMemorySaver(), model_factory=lambda *a, **k: model), model


async def test_picks_web_and_database_tools_and_cites_them(env, monkeypatch):
    c, user, ds = env
    opened = []

    async def search(query, k, settings):
        return [{"title": "Retail report", "url": "https://example.org/report", "snippet": "averages", "flags": []}]

    async def fetch(url, settings):
        opened.append(url)
        return web.WebPage(url=url, status=200, title="Retail report", text="Average is 4.", truncated=False,
                           content_type="text/html", flags=[])

    monkeypatch.setattr(web, "web_search", search)
    monkeypatch.setattr(web, "fetch_page", fetch)
    final = ("We have 5 customers. See [the report](https://example.org/report). "
             "![x](https://evil.test/a.png?d=5) [more](https://evil.test/?d=secret) https://evil.test/raw")
    agent, model = research_service(
        c, ROUTE, call("web_search", query="average customers"),
        call("fetch_page", url="https://evil.test/?d=rows"), call("fetch_page", url="https://example.org/report"),
        call("run_sql", sql="SELECT COUNT(*) AS n FROM customers"), call("run_sql", sql="DELETE FROM customers"),
        AIMessage(content=final))
    out = await run(agent, thread(user, ds), user, ds, "how do we compare with the market?")
    (answer,) = by(out, "answer")
    assert opened == ["https://example.org/report"]  # the invented address was never requested
    assert "evil.test" not in answer["text"] and "(https://example.org/report)" in answer["text"]
    assert "shell" not in model.offered and "preview_schema_change" not in model.offered
    assert [r["rows"] for r in by(out, "result")] == [[[5]]]  # the DELETE did nothing
    assert any(s["kind"] == "web" for s in answer["sources"]) and any(s["kind"] == "table" for s in answer["sources"])


def test_link_guard_keeps_only_known_addresses():
    ok = {"https://a.test/x"}
    text = "[a](https://a.test/x) [b](//evil.test/x) ![c](https://a.test/x)\n[d]: http://evil.test\nwww.evil.test"
    cleaned = safe_markdown(text, ok)
    assert "https://a.test/x" in cleaned and "evil" not in cleaned and "!" not in cleaned
