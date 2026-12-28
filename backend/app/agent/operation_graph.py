"""Checkpointed supervisor for short, reviewed workspace operations."""
from __future__ import annotations

import asyncio
import re

from langchain_core.messages import HumanMessage
from langgraph.graph import END, START, StateGraph

from app.agent.advice import advise
from app.agent.attachments import attachment_text
from app.agent.deps import emit, run_ctx
from app.agent.execution_nodes import answer, confirm_operation, execute_operation, prepare_approval
from app.agent.multi import split_operations
from app.agent.nodes.planning import clarify, decompose, route_intent
from app.agent.operation_nodes import (
    _NATURAL_TERMINAL, INJECTION_REFUSAL, _explicit_sql, clean_question, prepare_operation,
)
from app.agent.operation_policy import visible_schema
from app.agent.project import create_project, design_project
from app.agent.research import research_question
from app.agent.schema_reply import explain_draft, explain_schema
from app.agent.state import AgentState
from app.tools.datagen_request import wants_generated_rows

GUARD_BLOCK = 0.9
_DESIGN_ASK = re.compile(r"\b(create|build|make|design|set ?up|generate|implement|refer)\b|"
                         r"\b(db|database|schema|workspace|requirements?)\b", re.IGNORECASE)
_DOC_REF = re.compile(r"\b(create|build|make|design|generate)\b.*(\.md\b|\.pdf\b|attached|document|\bfile\b)", re.IGNORECASE)


async def ingest(state: AgentState) -> AgentState:
    try:
        question = clean_question(state["raw_question"])
    except ValueError as exc:
        return {"direct": str(exc)}
    return {
        "question": question,
        "attachment_notes": await attachment_text(state.get("attachments") or []),
        "open_datasource": "",
        "messages": [HumanMessage(content=question)],
        "intent": "", "direct": "", "sql": "", "operation": "", "approval": {}, "plan": {},
        "route": {}, "validation": {}, "status": "", "clarified": False, "subtasks": [], "research": {},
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
    if await ctx.llm.guard(question) >= GUARD_BLOCK:  # fails open: a second screen, not the safety layer
        return {"direct": INJECTION_REFUSAL}
    if wants_generated_rows(question):  # "generate 50 dummy rows for orders": deterministic write lane
        return {"intent": "sandbox_write"}
    if state.get("attachment_notes") and _DESIGN_ASK.search(question):  # requirements doc attached: design flow
        return {"intent": "design_project"}
    if not state.get("project") and not state.get("attachment_notes") and _DOC_REF.search(question):
        return {"direct": "I don't see an attached file. Use the paperclip to attach the requirements "
                          "(.md, .txt or .pdf), then send your message again."}
    if not ctx.llm.available:
        return {"intent": "data_question"}
    if _NATURAL_TERMINAL.search(question):  # "ssh in and ...": run it through the console, no clarifying detour
        return {"intent": "shell"}
    return await route_intent(state)


async def reply(state: AgentState) -> AgentState:
    if state["intent"] == "schema_question" and (state.get("project") or {}).get("ddl"):
        return {"direct": await explain_draft(state["question"], state["project"])}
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
    if state.get("intent") in {"data_question", "follow_up"} and state.get("route", {}).get("needs_decomposition"):
        return "decompose"
    if state.get("intent") in {"data_question", "follow_up", "sandbox_write", "shell"}:
        return "prepare"
    if state.get("intent") == "research":
        return "research"
    if state.get("intent") == "design_advice":
        return "advise"
    if state.get("intent") == "design_project":
        return "design"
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
        "design": design_project, "create_project": create_project,
        "decompose": decompose, "split": split_operations, "research": research_question,
    }
    for name, node in nodes.items():
        graph.add_node(name, node)
    graph.add_edge(START, "ingest")
    graph.add_conditional_edges("ingest", lambda s: "answer" if s.get("direct") else "route", ["answer", "route"])
    graph.add_conditional_edges("route", routed,
                                ["answer", "clarify", "prepare", "reply", "advise", "design", "decompose",
                                 "research"])
    graph.add_conditional_edges("decompose", lambda s: "split" if s.get("subtasks") else "prepare",
                                ["split", "prepare"])
    graph.add_edge("split", "answer")
    graph.add_edge("research", "answer")
    graph.add_conditional_edges("design", lambda s: "create_project" if s.get("project_create") else "answer",
                                ["create_project", "answer"])
    graph.add_edge("create_project", "answer")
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
