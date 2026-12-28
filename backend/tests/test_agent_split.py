# ruff: noqa: F811 - the env fixture is shared with the end-to-end tests
"""Multi-part questions are split, each part runs read-only, and writes never slip in."""
from tests.test_agent_db_ops import by, env, run, service, thread  # noqa: F401

ROUTE = {"intent": "data_question", "confidence": 0.9, "needs_decomposition": True}
PARTS = {"subtasks": [{"id": "a", "question": "How many customers?"}, {"id": "b", "question": "List three customers"}]}


async def test_each_part_is_answered(env):
    c, user, ds = env
    agent = service(c, ROUTE, PARTS, {"sql": "SELECT COUNT(*) AS n FROM customers", "plan": ["count"]},
                    {"sql": "SELECT name, joined_on FROM customers ORDER BY customer_id LIMIT 3", "plan": ["list"]})
    out = await run(agent, thread(user, ds), user, ds, "how many customers, and list three of them")
    (answer,) = by(out, "answer")
    assert "**1. How many customers?**" in answer["text"] and "**n:**" in answer["text"]
    assert "**2. List three customers**" in answer["text"] and "| name | joined_on |" in answer["text"]
    assert len(by(out, "result")) == 2 and answer["sources"]


async def test_a_part_that_drafts_a_write_is_refused(env):
    c, user, ds = env
    drop = {"sql": "DELETE FROM customers", "plan": ["no"]}
    agent = service(c, ROUTE, PARTS, drop, drop, drop, {"sql": "SELECT COUNT(*) AS n FROM customers", "plan": ["c"]})
    tid = thread(user, ds)
    before = await run(service(c, {"intent": "data_question", "confidence": 0.9},
                               {"sql": "SELECT COUNT(*) AS n FROM customers", "plan": ["c"]}),
                       thread(user, ds), user, ds, "count customers")
    out = await run(agent, tid, user, ds, "two things at once")
    (answer,) = by(out, "answer")
    assert "could not answer this part safely" in answer["text"] and not by(out, "interrupt")
    assert by(before, "result")[0]["rows"] == by(out, "result")[-1]["rows"]
