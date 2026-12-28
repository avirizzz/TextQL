"""Open-ended questions: a bounded agent that picks its own read-only and web tools."""
from __future__ import annotations

from langchain.agents import create_agent
from langchain_core.messages import HumanMessage

from app.agent.deps import RunCtx, emit, log, run_ctx
from app.agent.nodes.planning import _conversation
from app.agent.prompts.research import RESEARCH
from app.agent.state import AgentState
from app.security.injection import wrap_untrusted
from app.tools.agent_tools import ToolContext, build_tools
from app.tools.link_guard import safe_markdown, urls_in

# Nothing here writes, runs a shell or previews a change
RESEARCH_TOOLS = {"search_tables", "get_schema", "get_column_values", "lookup_glossary", "find_similar_queries",
                  "show_on_schema", "validate_sql", "explain_sql", "run_sql", "compute", "web_search", "fetch_page"}
MAX_TOOL_CALLS = 10
FAILED = "I could not finish that research. Try a narrower question."


def _tool_context(ctx: RunCtx, question: str, events: list) -> ToolContext:
    return ToolContext(
        user=ctx.user, ds_id=ctx.ds_id, registry=ctx.deps.registry, retriever=ctx.deps.retriever,
        settings=ctx.settings, question=question, docs=ctx.deps.docs.get(ctx.ds_id), max_calls=MAX_TOOL_CALLS,
        seen_urls=urls_in(question), sink=lambda type_, **data: events.append((type_, data)),
    )


async def research_question(state: AgentState) -> AgentState:
    ctx = run_ctx()
    if not ctx.llm.available:
        return {"direct": "Research needs an AI provider. You can still run SQL with the sql: prefix."}
    question, events = state["question"], []
    tools_ctx = _tool_context(ctx, question, events)
    tools = [t for t in build_tools(tools_ctx) if t.name in RESEARCH_TOOLS]
    history = "\n".join(f"{m['role']}: {m['text']}" for m in _conversation(state)[-6:])
    content = f"{wrap_untrusted('conversation', history, 2000)}\n{wrap_untrusted('question', question, 4600)}"
    if notes := "\n".join(state.get("attachment_notes") or []):  # links inside files can't be opened
        content += "\n" + wrap_untrusted("attachment", notes, 8000)
    text = ""
    for fallback in (False, True):
        try:
            ctx.llm.tracker.check()
            agent = create_agent(ctx.llm.raw("research", fallback=fallback), tools, system_prompt=RESEARCH)
            config = {**ctx.llm.config("research", fallback), "recursion_limit": 2 * MAX_TOOL_CALLS + 4}
            result = await agent.ainvoke({"messages": [HumanMessage(content=content)]}, config=config)
            text = result["messages"][-1].text.strip()
            break
        except Exception as exc:  # noqa: BLE001 - provider detail stays in the log
            log.warning("research_failed", error=type(exc).__name__, fallback=fallback)
            if tools_ctx.calls:  # don't repeat tool calls that already happened
                break
    for type_, data in events:
        emit(type_, **data)
    if tools_ctx.log:
        emit("plan", steps=[step.replace("_", " ") for step in tools_ctx.log[:MAX_TOOL_CALLS]], intent="research")
    for sql, result in tools_ctx.queries:
        emit("sql", sql=sql, attempt=1, dialect=ctx.dialect(), plan=[])
        emit("result", **result.model_dump(), sql=sql)
    cited = tools_ctx.pages or dict(list(tools_ctx.found.items())[:3])
    sources = [{"kind": "web", "label": title[:120], "detail": url} for url, title in cited.items()]
    last_sql = tools_ctx.queries[-1][0] if tools_ctx.queries else ""
    return {"direct": safe_markdown(text, tools_ctx.seen_urls)[:6000] or FAILED, "sql": last_sql,
            "operation": "read", "research": {"sources": sources},
            "validation": {"tables": sorted(tools_ctx.tables_used)}}
