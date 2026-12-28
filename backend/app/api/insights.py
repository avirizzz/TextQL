"""Run history, feedback learning, metrics, audit, preferences, memory and eval reports."""
import json
import subprocess
import sys
import threading

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_container, record, require_perm
from app.api.schemas import AuditOut, FeedbackIn, RunOut
from app.bootstrap import Container
from app.config import BACKEND_DIR
from app.core.types import UserCtx
from app.memory.store import Episode, UserPrefs, procedure_scope
from app.security.audit import list_audit, verify_chain
from app.security.auth import get_current_user
from app.store import repo
from app.store.db import session_scope

router = APIRouter(tags=["insights"])
Cont = Depends(get_container)
Admin = Depends(require_perm("audit"))
REPORT = BACKEND_DIR / "evals" / "reports" / "latest.json"
_eval_lock = threading.Lock()


@router.get("/runs", response_model=list[RunOut])
def runs(limit: int = Query(50, ge=1, le=200), user: UserCtx = Depends(get_current_user)):
    with session_scope() as s:
        rows = repo.list_runs(s, None if user.role == "admin" else user.id, limit)
        return [RunOut.model_validate(r) for r in rows]


@router.post("/runs/{run_id}/feedback", status_code=204)
def feedback(request: Request, run_id: str, body: FeedbackIn, user: UserCtx = Depends(get_current_user),
             c: Container = Cont):
    with session_scope() as s:
        run = repo.get_run(s, run_id)
        if run is None or run.user_id != user.id:
            raise HTTPException(status_code=404, detail="run not found")
        repo.add_feedback(s, run_id, user.id, body.rating, body.comment)
        ds_id, question, sql = run.datasource_id, run.question, run.sql
    # Feedback teaches the agent: thumbs-up SQL becomes a verified example, thumbs-down notes become rules
    if body.rating == "up" and sql and question:
        c.retriever.add_verified_query(ds_id, question, sql)
    if body.rating == "down" and body.comment:
        c.memory.add_procedure(procedure_scope(ds_id, user.id), body.comment[:300])
    c.memory.record_episode(ds_id, Episode(question=question, sql=sql, success=body.rating == "up",
                                           feedback=body.rating, note=(body.comment or None)))
    record(request, user, "run.feedback", run_id, {"rating": body.rating})
    return Response(status_code=204)


@router.get("/metrics/summary")
def metrics(hours: int = Query(24, ge=1, le=24 * 30), user: UserCtx = Depends(get_current_user)):
    with session_scope() as s:
        return repo.metrics_summary(s, hours)


@router.get("/audit", response_model=list[AuditOut])
def audit_log(limit: int = Query(100, ge=1, le=1000), action: str | None = Query(None, max_length=64),
              _: UserCtx = Admin):
    with session_scope() as s:
        return [AuditOut.model_validate(e) for e in list_audit(s, limit, action)]


@router.get("/audit/verify")
def audit_verify(_: UserCtx = Admin):
    with session_scope() as s:
        ok, broken = verify_chain(s)
    return {"ok": ok, "broken_id": broken}


@router.get("/me/preferences", response_model=UserPrefs)
def get_prefs(user: UserCtx = Depends(get_current_user), c: Container = Cont):
    return c.memory.get_prefs(user.id)


@router.put("/me/preferences", response_model=UserPrefs)
def put_prefs(request: Request, prefs: UserPrefs, user: UserCtx = Depends(get_current_user), c: Container = Cont):
    c.memory.set_prefs(user.id, prefs)
    record(request, user, "me.preferences")
    return c.memory.get_prefs(user.id)


@router.get("/me/memory")
def memory(user: UserCtx = Depends(get_current_user), c: Container = Cont):
    return c.memory.list_facts(user.id)


@router.delete("/me/memory/{key}", status_code=204)
def forget(request: Request, key: str, user: UserCtx = Depends(get_current_user), c: Container = Cont):
    c.memory.forget_fact(user.id, key[:128])
    record(request, user, "me.memory_forget", key[:64])
    return Response(status_code=204)


@router.get("/evals/latest")
def evals_latest(_: UserCtx = Depends(get_current_user)):
    if not REPORT.exists():
        raise HTTPException(status_code=404, detail="no evaluation report yet")
    return json.loads(REPORT.read_text())


@router.post("/evals/run")
async def evals_run(request: Request, user: UserCtx = Depends(require_perm("evals"))):
    if not _eval_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="an evaluation is already running")

    def go() -> None:
        try:
            subprocess.run([sys.executable, "-m", "evals.run", "--limit", "20"], cwd=BACKEND_DIR, timeout=1800,
                           check=False, capture_output=True)
        finally:
            _eval_lock.release()

    threading.Thread(target=go, daemon=True).start()
    await run_in_threadpool(record, request, user, "evals.run")
    return {"started": True}
