"""End-to-end agent runs (scripted model, real sandbox): writes, schema changes, advice, value grounding."""
import json
import sqlite3

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langgraph.checkpoint.memory import InMemorySaver

from app.agent.deps import AgentDeps
from app.agent.service import AgentService
from app.bootstrap import build_container
from app.config import Settings
from app.core.types import UserCtx
from app.store import repo
from app.store.db import session_scope


@pytest.fixture
def env(tmp_path):
    s = Settings(_env_file=None, groq_api_key=None, prompt_guard_model=None, var_dir=tmp_path / "var")
    for p in (s.var_dir, s.sandboxes_dir, s.uploads_dir):
        p.mkdir(parents=True, exist_ok=True)
    c = build_container(s, use_embeddings=False)
    with session_scope() as db:
        uid = repo.create_user(db, "ana", "analyst-password-1", "analyst").id
    user = UserCtx(id=uid, username="ana", role="analyst")
    sb = c.sandboxes.create("ana", "shop", "starter")
    return c, user, sb.id


def service(c, *responses):
    model = FakeListChatModel(responses=[json.dumps(r) if isinstance(r, dict) else r for r in responses])
    deps = AgentDeps(settings=c.settings, registry=c.registry, retriever=c.retriever, memory=c.memory,
                     sandboxes=c.sandboxes, docs=c.docs, session_factory=session_scope)
    return AgentService(deps, InMemorySaver(), model_factory=lambda *a, **k: model)


def thread(user, ds):
    with session_scope() as db:
        return repo.create_thread(db, user.id, ds).id


async def run(agent, tid, user, ds, message=None, resume=None):
    return [e async for e in agent.astream(thread_id=tid, user=user, datasource_id=ds, message=message, resume=resume)]


def by(events, kind):
    return [e.data for e in events if e.type == kind]


def columns(c, ds, table):
    con = sqlite3.connect(c.sandboxes.db_path(ds))
    try:
        return [r[1] for r in con.execute(f"PRAGMA table_info({table})")]
    finally:
        con.close()


async def test_alter_table_needs_approval_then_applies_with_snapshot(env):
    c, user, ds = env
    agent = service(c, {"intent": "sandbox_write", "confidence": 0.95},
                    {"sql": "ALTER TABLE customers ADD COLUMN loyalty_points INTEGER DEFAULT 0", "plan": ["add"]})
    tid = thread(user, ds)
    first = await run(agent, tid, user, ds, "add a loyalty points column to customers")
    (ask,) = by(first, "interrupt")
    assert ask["kind"] == "approve_write" and ask["requires_passkey"] is False
    assert ask["changes"][0]["op"] == "add_column"
    assert any(e["mode"] == "preview" for e in by(first, "schema"))
    assert "loyalty_points" not in columns(c, ds, "customers")  # nothing happens before approval
    done = await run(agent, tid, user, ds, resume={"approved": True})
    assert "loyalty_points" in columns(c, ds, "customers")
    assert any(e["mode"] == "applied" for e in by(done, "schema"))
    src = by(done, "answer")[0]["sources"]  # citation: table + where the database file lives
    assert src[0]["label"].endswith(".customers") and str(c.sandboxes.db_path(ds)) in src[0]["detail"]
    assert src[0]["kind"] == "write" and src[0]["detail"].startswith("Written at ")
    assert "Will write to" in ask["message"] and str(c.sandboxes.db_path(ds)) in ask["message"]
    assert c.sandboxes.get(ds).snapshots, "a recovery snapshot is taken first"


async def test_rejected_write_changes_nothing(env):
    c, user, ds = env
    agent = service(c, {"intent": "sandbox_write", "confidence": 0.95},
                    {"sql": "DELETE FROM orders WHERE status = 'canceled'"})
    tid = thread(user, ds)
    await run(agent, tid, user, ds, "remove canceled orders")
    out = await run(agent, tid, user, ds, resume={"approved": False})
    assert "No changes" in by(out, "answer")[0]["text"]


async def test_design_advice_previews_then_applies_on_request(env):
    c, user, ds = env
    ddl = "CREATE TABLE loyalty_tiers (tier_id INTEGER PRIMARY KEY, name TEXT NOT NULL, min_points INTEGER)"
    agent = service(c, {"intent": "design_advice", "confidence": 0.9},
                    {"summary": "Plan for a loyalty program.", "suggestions": [{"title": "Add tiers", "why": "Rank members"}],
                     "proposed_sql": ddl},
                    {"intent": "sandbox_write", "confidence": 0.9})
    tid = thread(user, ds)
    advice = await run(agent, tid, user, ds, "we plan to launch a loyalty program, what should change?")
    assert "Add tiers" in by(advice, "answer")[0]["text"]
    assert by(advice, "schema")[0]["changes"][0]["op"] == "add_table"
    assert "loyalty_tiers" not in columns(c, ds, "sqlite_master") and not columns(c, ds, "loyalty_tiers")
    ask = await run(agent, tid, user, ds, "apply the suggested changes")
    assert by(ask, "interrupt")[0]["sql"].startswith("CREATE TABLE loyalty_tiers")
    await run(agent, tid, user, ds, resume={"approved": True})
    assert columns(c, ds, "loyalty_tiers") == ["tier_id", "name", "min_points"]


async def test_primary_database_refuses_writes(env):
    c, user, _ = env
    agent = service(c, {"intent": "sandbox_write", "confidence": 0.95})
    out = await run(agent, thread(user, "retail"), user, "retail", "delete all orders")
    assert "read-only" in by(out, "answer")[0]["text"] and not by(out, "interrupt")


async def test_wrong_filter_value_is_caught_and_retried(env):
    c, user, ds = env
    agent = service(c, {"intent": "data_question", "confidence": 0.95},
                    {"sql": "SELECT COUNT(*) AS n FROM orders WHERE status = 'fulfilled'"},
                    {"sql": "SELECT COUNT(*) AS n FROM orders WHERE status = 'paid'"})
    out = await run(agent, thread(user, ds), user, ds, "how many paid orders?")
    errors = [v for v in by(out, "validation") if not v["ok"]]
    assert errors and "stored values" in errors[0]["errors"][0]
    assert by(out, "result")[0]["rows"][0][0] > 0


async def test_terminal_agent_drafts_change_but_never_applies_it(env):
    c, user, ds = env
    agent = service(c, {"intent": "sandbox_write", "confidence": 0.95},
                    {"sql": "CREATE INDEX ix_orders_status ON orders(status)"})
    out = [e async for e in agent.astream(thread_id=thread(user, ds), user=user, datasource_id=ds,
                                          message="add an index on order status", _terminal_only=True)]
    (answer,) = by(out, "answer")
    assert answer["proposal"] is True and answer["sql"].startswith("CREATE INDEX")
    assert not by(out, "interrupt")
    con = sqlite3.connect(c.sandboxes.db_path(ds))
    assert not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'ix_orders_status'").fetchall()


async def test_runs_are_recorded_for_the_studio(env):
    c, user, ds = env
    agent = service(c, {"intent": "data_question", "confidence": 0.95},
                    {"sql": "SELECT COUNT(*) AS n FROM orders WHERE status = 'paid'"})
    out = await run(agent, thread(user, ds), user, ds, "how many paid orders?")
    run_id = by(out, "run_started")[0]["run_id"]
    trace = json.loads((c.settings.var_dir / "traces" / f"{run_id}.json").read_text())
    kinds = {(s["kind"], s["component"]) for s in trace["steps"]}
    assert ("node_start", "langgraph") in kinds and ("llm_start", "llm") in kinds
    assert ("event", "guard") in kinds and ("event", "database") in kinds
    assert trace["status"] == "completed" and trace["question"] == "how many paid orders?"


async def test_project_requirements_to_database(env):
    c, user, ds = env
    v1 = {"name": "Clinic", "summary": "Appointments for a small clinic.",
          "tables": [{"name": "patients", "purpose": "people"}, {"name": "appointments", "purpose": "visits"}],
          "ddl": "CREATE TABLE patients (id INTEGER PRIMARY KEY, name TEXT NOT NULL); "
                 "CREATE TABLE appointments (id INTEGER PRIMARY KEY, patient_id INTEGER NOT NULL REFERENCES patients(id), "
                 "starts_at TEXT NOT NULL)",
          "seed_sql": "INSERT INTO patients VALUES (1, 'Ada'); INSERT INTO appointments VALUES (1, 1, '2026-01-05 09:00')"}
    v2 = {**v1, "reply": "Added doctors.", "tables": v1["tables"] + [{"name": "doctors", "purpose": "staff"}],
          "ddl": v1["ddl"] + "; CREATE TABLE doctors (id INTEGER PRIMARY KEY, name TEXT NOT NULL)"}
    agent = service(c, {"intent": "design_project", "confidence": 0.95}, v1,
                    {"intent": "design_project", "confidence": 0.95}, v2,
                    {"intent": "design_project", "confidence": 0.95})
    tid = thread(user, ds)
    first = await run(agent, tid, user, ds, "Design a database for my clinic: patients book appointments.")
    preview = by(first, "schema")[0]
    assert preview["project"] and {ch["table"] for ch in preview["changes"]} == {"patients", "appointments"}
    follow = await run(agent, tid, user, ds, "please also track which doctor sees each patient")
    assert "doctors" in by(follow, "answer")[0]["text"]
    ask = await run(agent, tid, user, ds, "create the database")
    assert by(ask, "interrupt")[0]["kind"] == "approve_write"
    done = await run(agent, tid, user, ds, resume={"approved": True})
    new_id = by(done, "answer")[0]["open_datasource"]
    created = c.sandboxes.get(new_id)
    assert created.name == "Clinic" and created.tables == 3 and created.owner == "ana"
    con = sqlite3.connect(c.sandboxes.db_path(new_id))
    assert con.execute("SELECT name FROM patients").fetchall() == [("Ada",)]


async def test_uploaded_requirements_document_is_read(env, monkeypatch, tmp_path):
    from app.core.types import AttachmentRef
    from app.multimodal import documents, uploads

    c, user, ds = env
    doc = tmp_path / "req.md"
    doc.write_text("Gym: members, trainers, classes, bookings.")
    seen = []
    monkeypatch.setattr(uploads, "resolve", lambda uid, fid: doc)
    monkeypatch.setattr(documents, "extract_text", lambda p: seen.append(p) or p.read_text())
    design = {"name": "Gym", "summary": "Gym bookings.", "tables": [{"name": "members", "purpose": "people"}],
              "ddl": "CREATE TABLE members (id INTEGER PRIMARY KEY, name TEXT NOT NULL)", "seed_sql": ""}
    agent = service(c, design)  # attachment routes to design directly
    ref = AttachmentRef(id="a" * 32, kind="document", name="req.md")
    out = [e async for e in agent.astream(thread_id=thread(user, ds), user=user, datasource_id=ds,
                                          message="Design a database for the attached requirements.", attachments=[ref])]
    assert seen == [doc] and by(out, "schema")[0]["project"] is True


async def test_design_builds_into_the_empty_new_workspace(env):
    c, user, _ = env
    ws = c.sandboxes.create_from_sql("ana", "Gym", "").id
    design = {"name": "Gym", "summary": "Gym.", "tables": [{"name": "members", "purpose": "people"}],
              "ddl": "CREATE TABLE members (id INTEGER PRIMARY KEY, name TEXT NOT NULL)",
              "seed_sql": "INSERT INTO members VALUES (1, 'Sam')"}
    agent = service(c, {"intent": "design_project", "confidence": 0.9}, design,
                    {"intent": "design_project", "confidence": 0.9})
    tid = thread(user, ws)
    await run(agent, tid, user, ws, "Design a new database called Gym for this project: members and classes.")
    await run(agent, tid, user, ws, "create the database")
    done = await run(agent, tid, user, ws, resume={"approved": True})
    assert by(done, "answer")[0]["open_datasource"] == ws  # built in place, no second database
    assert c.sandboxes.get(ws).tables == 1 and len(c.sandboxes.list("ana")) == 2  # starter + Gym


async def test_attached_document_goes_straight_to_design_without_questions(env, monkeypatch, tmp_path):
    from app.core.types import AttachmentRef
    from app.multimodal import documents, uploads

    c, user, ds = env
    doc = tmp_path / "req.md"
    doc.write_text("School: students, courses.")
    monkeypatch.setattr(uploads, "resolve", lambda uid, fid: doc)
    monkeypatch.setattr(documents, "extract_text", lambda p: p.read_text())
    design = {"name": "School", "summary": "School.", "tables": [{"name": "students", "purpose": "people"}],
              "ddl": "CREATE TABLE students (id INTEGER PRIMARY KEY, name TEXT NOT NULL)", "seed_sql": ""}
    agent = service(c, design)  # no router reply queued: the route must not need the LLM
    ref = AttachmentRef(id="b" * 32, kind="document", name="req.md")
    out = [e async for e in agent.astream(thread_id=thread(user, ds), user=user, datasource_id=ds,
                                          message="refer to this and create a db", attachments=[ref])]
    assert not by(out, "interrupt") and by(out, "schema")[0]["project"] is True


async def test_create_from_document_without_attachment_says_so(env):
    c, user, ds = env
    agent = service(c)
    out = await run(agent, thread(user, ds), user, ds, "create a db for the .md requirements that have been given")
    assert not by(out, "interrupt") and "attach" in by(out, "answer")[0]["text"].lower()


async def test_follow_up_about_pending_draft_answers_from_draft_and_keeps_preview(env):
    c, user, ws = env
    design = {"name": "School", "summary": "School.", "tables": [{"name": "marks", "purpose": "scores"}],
              "ddl": "CREATE TABLE marks (id INTEGER PRIMARY KEY, score INTEGER)", "seed_sql": ""}
    agent = service(c, {"intent": "design_project", "confidence": 0.9}, design,
                    {"intent": "schema_question", "confidence": 0.9}, "Marks hold each student's score.")
    tid = thread(user, ws)
    await run(agent, tid, user, ws, "Design a new database for a school with marks.")
    out = await run(agent, tid, user, ws, "Regarding marks (score): what will these be for?")
    assert "score" in by(out, "answer")[0]["text"]
    assert not by(out, "schema"), "no focus event may replace the draft preview"
