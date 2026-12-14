"""Checkpointed supervisor for short, reviewed workspace operations."""
from __future__ import annotations

import asyncio

from langchain_core.messages import HumanMessage
from langgraph.graph import END, START, StateGraph

from app.agent.advice import advise
from app.agent.deps import emit, run_ctx
from app.agent.execution_nodes import answer, confirm_operation, execute_operation, prepare_approval
from app.agent.nodes.planning import clarify, route_intent
from app.agent.operation_nodes import _explicit_sql, clean_question, prepare_operation
from app.agent.operation_policy import visible_schema
from app.agent.schema_reply import explain_schema
from app.agent.state import AgentState


def ingest(state: AgentState) -> AgentState:
    try:
        question = clean_question(state["raw_question"])
    except ValueError as exc:
        return {"direct": str(exc)}
    return {
        "question": question,
        "messages": [HumanMessage(content=question)],
        "intent": "", "direct": "", "sql": "", "operation": "", "approval": {}, "plan": {},
        "route": {}, "validation": {}, "status": "", "clarified": False,
    }


async def route(state: AgentState) -> AgentState:
    ctx = run_ctx()
    question = state["question"]
    try:
        question = clean_question(question)
    except ValueError as exc:
        return {"direct": str(exc)}
    explicit, lane = _explicit_sql(question)
    if explicit:
        return {"intent": "shell" if lane == "terminal" or state.get("terminal_only") else "data_question"}
    if not ctx.llm.available:
        return {"intent": "data_question"}
    return await route_intent(state)


async def reply(state: AgentState) -> AgentState:
    if state["intent"] == "schema_question":
        try:
            return {"direct": await explain_schema(state["question"])}
        except Exception:  # noqa: BLE001 - fall back to the plain table list
            tables = await asyncio.to_thread(visible_schema, run_ctx())
            emit("tables", tables=[t.name for t in tables])
            names = ", ".join(f"`{t.name}`" for t in tables[:20])
            return {"direct": f"This workspace has **{len(tables)} accessible tables**. {names}."}
    if state["intent"] == "smalltalk":
        return {"direct": "Tell me what to investigate in this workspace or pick a conversation starter."}
    return {"direct": "Tell me what to investigate or change in the active database workspace."}


def routed(state: AgentState) -> str:
    if state.get("direct"):
        return "answer"
    if state.get("intent") == "ambiguous":
        return "reply" if state.get("clarified") else "clarify"
    if state.get("intent") in {"data_question", "follow_up", "sandbox_write", "shell"}:
        return "prepare"
    if state.get("intent") == "design_advice":
        return "advise"
    return "reply"


def prepared(state: AgentState) -> str:
    if state.get("direct") or state.get("status") == "failed":
        return "answer"
    if state.get("operation") == "write" or state.get("plan", {}).get("requires_approval"):
        return "approval"
    return "execute"


def compile_operations(checkpointer):
    graph = StateGraph(AgentState)
    nodes = {
        "ingest": ingest, "route": route, "clarify": clarify, "reply": reply,
        "prepare": prepare_operation, "approval": prepare_approval, "confirm": confirm_operation,
        "execute": execute_operation, "answer": answer, "advise": advise,
    }
    for name, node in nodes.items():
        graph.add_node(name, node)
    graph.add_edge(START, "ingest")
    graph.add_conditional_edges("ingest", lambda s: "answer" if s.get("direct") else "route", ["answer", "route"])
    graph.add_conditional_edges("route", routed, ["answer", "clarify", "prepare", "reply", "advise"])
    graph.add_edge("advise", "answer")
    graph.add_edge("clarify", "route")
    graph.add_edge("reply", "answer")
    graph.add_conditional_edges("prepare", prepared, ["answer", "approval", "execute"])
    graph.add_conditional_edges("approval", lambda s: "answer" if s.get("status") == "failed" else "confirm",
                                ["answer", "confirm"])
    graph.add_conditional_edges("confirm", lambda s: "answer" if s.get("direct") else "execute", ["answer", "execute"])
    graph.add_edge("execute", "answer")
    graph.add_edge("answer", END)
    return graph.compile(checkpointer=checkpointer)
