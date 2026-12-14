"""Question routing and decomposition without tools or database access."""
from __future__ import annotations

import json

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.types import interrupt

from app.agent.deps import emit, run_ctx
from app.agent.llm import StructuredOutputError
from app.agent.prompts.planning import DECOMPOSE, ROUTE
from app.agent.schemas import Decomposition, RouteDecision
from app.agent.state import AgentState
from app.security.injection import clean_user_text, wrap_untrusted

_MIN_ROUTE_CONFIDENCE = 0.55
_DATA_INTENTS = {"data_question", "follow_up"}
_MAX_SUBTASKS = 4
_DEFAULT_CLARIFICATION = "What would you like to find out from this database?"


def _question(state: AgentState) -> str:
    return state.get("question") or state.get("raw_question", "")


def _conversation(state: AgentState) -> list[dict[str, str]]:
    messages = state.get("messages", [])
    current = state.get("raw_question") or _question(state)
    if messages and isinstance(messages[-1], HumanMessage) and messages[-1].content == current:
        messages = messages[:-1]
    return [
        {"role": "user" if isinstance(m, HumanMessage) else "assistant", "text": m.text[:300]}
        for m in messages[-16:]
        if isinstance(m, (HumanMessage, AIMessage))
    ]


def _options(candidates: list[str]) -> list[str]:
    choices = (clean_user_text(item, max_chars=120).strip() for item in candidates)
    return list(dict.fromkeys(item for item in choices if item))[:4]


async def route_intent(state: AgentState) -> AgentState:
    ctx = run_ctx()
    question = _question(state)
    context = wrap_untrusted("conversation", json.dumps(_conversation(state), ensure_ascii=False), 6000)
    request = wrap_untrusted("question", question, 8500)
    try:
        route = await ctx.llm.structured(
            "route", RouteDecision, [SystemMessage(content=ROUTE), HumanMessage(content=f"{context}\n{request}")]
        )
    except StructuredOutputError:
        route = RouteDecision(intent="ambiguous", confidence=0.0)
    classified = {"intent", "confidence"} <= route.model_fields_set
    intent = route.intent if classified and route.confidence >= _MIN_ROUTE_CONFIDENCE else "ambiguous"
    standalone = clean_user_text(route.standalone_question).strip()
    if intent == "follow_up" and standalone:
        question = standalone
    ctx.intent = intent
    route_data = route.model_dump()
    route_data.update(
        intent=intent,
        confidence=route.confidence if classified else 0.0,
        needs_decomposition=route.needs_decomposition and intent in _DATA_INTENTS,
        standalone_question=standalone if intent == "follow_up" else "",
        clarifying_question=clean_user_text(route.clarifying_question, max_chars=400).strip(),
        options=_options(route.options),
    )
    return {"route": route_data, "intent": intent, "question": question}


def clarify(state: AgentState) -> AgentState:
    route = state.get("route", {})
    request = {
        "kind": "clarify",
        "question": route.get("clarifying_question") or _DEFAULT_CLARIFICATION,
        "options": route.get("options", []),
    }
    while True:
        payload = interrupt(request)
        raw = payload.get("answer") if isinstance(payload, dict) else None
        answer = clean_user_text(raw).strip() if isinstance(raw, str) else ""
        if answer:
            return {"question": f"{_question(state)[:4400]}\nClarification: {answer}", "clarified": True}


async def decompose(state: AgentState) -> AgentState:
    if state.get("intent") not in _DATA_INTENTS or not state.get("route", {}).get("needs_decomposition"):
        return {"subtasks": []}
    try:
        plan = await run_ctx().llm.structured(
            "decompose",
            Decomposition,
            [SystemMessage(content=DECOMPOSE), HumanMessage(content=wrap_untrusted("question", _question(state), 8500))],
        )
    except StructuredOutputError:
        return {"subtasks": []}
    questions: dict[str, str] = {}
    for task in plan.subtasks:
        question = clean_user_text(task.question).strip()
        if question:
            questions.setdefault(question.casefold(), question)
    if not 2 <= len(questions) <= _MAX_SUBTASKS:
        return {"subtasks": []}
    subtasks = [{"id": str(i), "question": question} for i, question in enumerate(questions.values(), start=1)]
    emit("plan", steps=list(questions.values()), intent=state["intent"], subtasks=subtasks)
    return {"subtasks": subtasks}
