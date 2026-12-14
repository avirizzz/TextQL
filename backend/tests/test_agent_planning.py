import json
from collections.abc import Iterator
from contextlib import contextmanager
from unittest.mock import Mock

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from app.agent.deps import AgentDeps, RunCtx, current_run
from app.agent.llm import ModelRouter
from app.agent.nodes.planning import clarify, decompose, route_intent
from app.agent.state import AgentState
from app.config import Settings
from app.core.types import UserCtx


@contextmanager
def scripted(*responses: dict | str) -> Iterator[RunCtx]:
    settings = Settings(_env_file=None, groq_api_key=None)
    model = FakeListChatModel(responses=[json.dumps(value) if isinstance(value, dict) else value
                                         for value in responses])
    ctx = RunCtx(Mock(spec=AgentDeps), UserCtx(id=1, username="analyst", role="analyst"),
                 "retail", "thread", "run", ModelRouter(settings, factory=lambda *args, **kwargs: model))
    token = current_run.set(ctx)
    try:
        yield ctx
    finally:
        current_run.reset(token)


async def test_confident_follow_up_uses_standalone_question():
    with scripted({
        "intent": "follow_up", "confidence": 0.9, "standalone_question": "What was 2024 revenue by region?",
    }) as ctx:
        update = await route_intent({
            "question": "Now only 2024",
            "messages": [
                HumanMessage(content="What was revenue by region?"),
                AIMessage(content="Here are the totals by region."),
                HumanMessage(content="Now only 2024"),
            ],
        })
    assert update["intent"] == ctx.intent == "follow_up"
    assert update["question"] == "What was 2024 revenue by region?"
    assert ctx.llm.tracker.calls[0]["purpose"] == "route"


async def test_low_confidence_does_not_dispatch_a_write():
    with scripted({
        "intent": "sandbox_write", "confidence": 0.4, "needs_decomposition": True,
        "standalone_question": "Alter the fiscal calendar", "clarifying_question": "Which fiscal year?",
        "options": ["2024", " 2024 ", "", "2025"],
    }):
        update = await route_intent({"question": "Change the period"})
    assert update["intent"] == "ambiguous"
    assert update["question"] == "Change the period"
    assert update["route"]["clarifying_question"] == "Which fiscal year?"
    assert update["route"]["options"] == ["2024", "2025"]
    assert not update["route"]["needs_decomposition"]


@pytest.mark.parametrize("responses", [("garbled", "still garbled"), ({},), ({"intent": "sandbox_write"},)])
async def test_incomplete_route_does_not_fall_through_to_sql(responses):
    with scripted(*responses):
        update = await route_intent({"question": "Compare them"})
    assert update["intent"] == "ambiguous"
    assert update["route"]["confidence"] == 0.0
    assert update["question"] == "Compare them"


async def test_clarification_rejects_approval_and_resumes_with_answer():
    builder = StateGraph(AgentState)
    builder.add_node("clarify", clarify)
    builder.add_edge(START, "clarify")
    builder.add_edge("clarify", END)
    graph = builder.compile(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "clarify-test"}}
    first = await graph.ainvoke({
        "question": "What were sales?", "route": {"clarifying_question": "Which year?", "options": ["2024"]},
    }, config)
    assert first["__interrupt__"][0].value == {
        "kind": "clarify", "question": "Which year?", "options": ["2024"],
    }
    invalid = await graph.ainvoke(Command(resume={"approved": True}), config)
    assert invalid["__interrupt__"][0].value == first["__interrupt__"][0].value
    result = await graph.ainvoke(Command(resume={"answer": "  2024\u200b  "}), config)
    assert result["clarified"] is True
    assert result["question"] == "What were sales?\nClarification: 2024"


async def test_decomposition_streams_distinct_subtasks_with_local_ids():
    builder = StateGraph(AgentState)
    builder.add_node("decompose", decompose)
    builder.add_edge(START, "decompose")
    builder.add_edge("decompose", END)
    graph = builder.compile()
    tasks = [
        {"id": "model-1", "question": "What was 2024 revenue?"},
        {"id": "model-1", "question": "How many customers churned in 2024?"},
        {"question": " what was 2024 REVENUE? "},
    ]
    with scripted({"subtasks": tasks}):
        chunks = [chunk async for chunk in graph.astream({
            "intent": "data_question", "route": {"needs_decomposition": True},
            "question": "Give me 2024 revenue and the number of customers who churned in 2024",
        }, stream_mode=["custom", "updates"])]
    event = next(value for mode, value in chunks if mode == "custom")
    assert event.type == "plan"
    assert event.data == {
        "intent": "data_question",
        "steps": [task["question"] for task in tasks[:2]],
        "subtasks": [{"id": str(i), "question": task["question"]} for i, task in enumerate(tasks[:2], 1)],
    }


async def test_decomposition_falls_back_if_model_exceeds_limit():
    with scripted({"subtasks": [{"question": f"What about city {i}?"} for i in range(5)]}):
        result = await decompose({
            "intent": "data_question", "route": {"needs_decomposition": True}, "question": "Compare cities",
        })
    assert result["subtasks"] == []
