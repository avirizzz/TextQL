"""Thread CRUD, history and checkpoints."""
from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.api.deps import agent_or_none, get_container, get_ds, record, require_perm
from app.api.schemas import ThreadCreate, ThreadOut, ThreadPatch
from app.bootstrap import Container
from app.core.types import UserCtx
from app.store import repo
from app.store.db import session_scope

router = APIRouter(prefix="/threads", tags=["threads"])
Reader = Depends(require_perm("read"))


def own_thread(user: UserCtx, thread_id: str) -> ThreadOut:
    with session_scope() as s:
        t = repo.get_thread(s, user.id, thread_id)
        if t is None:
            raise HTTPException(status_code=404, detail="thread not found")
        return ThreadOut.model_validate(t)


@router.get("", response_model=list[ThreadOut])
def list_threads(user: UserCtx = Reader, c: Container = Depends(get_container)) -> list[ThreadOut]:
    visible = {d.id for d in c.registry.list(user)} if c.enterprise else None
    with session_scope() as s:
        return [ThreadOut.model_validate(t) for t in repo.list_threads(s, user.id)
                if visible is None or t.datasource_id in visible]


@router.post("", response_model=ThreadOut, status_code=201)
def create_thread(request: Request, body: ThreadCreate, user: UserCtx = Reader,
                  c: Container = Depends(get_container)) -> ThreadOut:
    get_ds(c, body.datasource_id, user)
    with session_scope() as s:
        t = repo.create_thread(s, user.id, body.datasource_id, body.title or "New chat")
        record(request, user, "thread.create", t.id, {"datasource": t.datasource_id}, s=s)
        return ThreadOut.model_validate(t)


@router.get("/{thread_id}")
async def get_thread(request: Request, thread_id: str, user: UserCtx = Reader) -> dict:
    thread = own_thread(user, thread_id)
    state: dict = {}
    agent = agent_or_none(request)
    if agent is not None:
        try:
            state = await agent.thread_state(thread_id)
        except Exception:  # noqa: BLE001 - history is best effort
            state = {}
    return {"thread": thread, "messages": state.get("messages", []), "interrupt": state.get("interrupt")}


@router.patch("/{thread_id}", response_model=ThreadOut)
def rename_thread(request: Request, thread_id: str, body: ThreadPatch, user: UserCtx = Reader) -> ThreadOut:
    with session_scope() as s:
        t = repo.rename_thread(s, user.id, thread_id, body.title)
        if t is None:
            raise HTTPException(status_code=404, detail="thread not found")
        record(request, user, "thread.rename", t.id, s=s)
        return ThreadOut.model_validate(t)


@router.delete("/{thread_id}", status_code=204)
def delete_thread(request: Request, thread_id: str, user: UserCtx = Reader) -> Response:
    with session_scope() as s:
        if not repo.delete_thread(s, user.id, thread_id):
            raise HTTPException(status_code=404, detail="thread not found")
        record(request, user, "thread.delete", thread_id, s=s)
    request.app.state.runs.cancel(thread_id)
    return Response(status_code=204)


@router.get("/{thread_id}/checkpoints")
async def checkpoints(request: Request, thread_id: str, user: UserCtx = Reader) -> list[dict]:
    own_thread(user, thread_id)
    agent = agent_or_none(request)
    if agent is None:
        return []
    try:
        return await agent.checkpoints(thread_id)
    except Exception:  # noqa: BLE001
        return []
