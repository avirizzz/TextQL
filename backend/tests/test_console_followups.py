# ruff: noqa: F811 - the env fixture is shared with the end-to-end tests
"""The console keeps one conversation per connection and answers the agent's questions itself."""
from app.shell import ShellSession
from tests.test_agent_db_ops import env, service  # noqa: F401


async def say(shell, line: str) -> str:
    return "".join([chunk async for chunk in shell.handle(line)])


def console(c, user, ds, agent) -> ShellSession:
    return ShellSession(user, c.registry, c.sandboxes, agent, ds, settings=c.settings, plain=True)


async def test_clarifying_question_is_answered_in_the_console(env):
    c, user, ds = env
    agent = service(c, {"intent": "ambiguous", "confidence": 0.9, "clarifying_question": "Which count?",
                        "options": ["customers", "orders"]},
                    {"intent": "data_question", "confidence": 0.9},
                    {"sql": "SELECT COUNT(*) AS n FROM customers", "plan": ["count"]})
    shell = console(c, user, ds, agent)
    first = await say(shell, "how many are there?")
    assert "Which count?" in first and "1. customers" in first and shell.prompt() == "answer> "
    done = await say(shell, "1")
    assert "SELECT COUNT(*) AS n FROM customers" in done and shell.pending is None


async def test_follow_ups_share_the_conversation_until_disconnect(env):
    c, user, ds = env
    turn = [{"intent": "data_question", "confidence": 0.9}, {"sql": "SELECT COUNT(*) FROM customers", "plan": ["c"]}]
    shell = console(c, user, ds, service(c, *turn, *turn))
    await say(shell, "how many customers are there?")
    thread = shell.conversation
    await say(shell, "and count them again please")
    state = await shell.agent.thread_state(thread)
    assert shell.conversation == thread and [m["role"] for m in state["messages"]] == ["user", "assistant"] * 2
    await say(shell, "exit")
    assert shell.conversation == ""
