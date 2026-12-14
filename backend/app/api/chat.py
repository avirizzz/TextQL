"""Chat streaming: send a message, resume an interrupt, cancel a run."""
import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from sse_starlette.sse import EventSourceResponse

from app import config as cfg
from app.api.deps import get_container, record, require_agent, require_perm
from app.api.schemas import MessageIn, ResumeIn
from app.api.streaming import sse_run
from app.api.threads import own_thread
from app.api.workspaces import for_agent
from app.bootstrap import Container
from app.core.types import AttachmentRef, UserCtx
from app.multimodal import uploads
from app.security.injection import clean_user_text
from app.security.ratelimit import limiter

router = APIRouter(prefix="/threads", tags=["chat"])
Asker = Depends(require_perm("ask"))


def _attachments(user: UserCtx, items: list) -> list[AttachmentRef]:
    refs: list[AttachmentRef] = []
    for a in items:
        try:  # trust server-side metadata, never the client's kind/name
            meta = uploads.metadata(user.id, a.id)
            uploads.resolve(user.id, a.id)
        except uploads.UploadError:
            raise HTTPException(status_code=400, detail="attachment not found") from None
        refs.append(AttachmentRef(id=a.id, kind=meta["kind"], name=meta["name"]))
    return refs


def _stream(request: Request, thread_id: str, user: UserCtx, ds_id: str, **kwargs: Any):
    agent = request.app.state.agent
    return sse_run(request.app.state.runs, thread_id,
                   lambda: agent.astream(thread_id=thread_id, user=user, datasource_id=ds_id, **kwargs))


@router.post("/{thread_id}/messages")
@limiter.limit(lambda: cfg.get_settings().ask_rate_limit)
async def send_message(request: Request, thread_id: str, body: MessageIn, user: UserCtx = Asker,
                       c: Container = Depends(get_container), _a: Any = Depends(require_agent)) -> EventSourceResponse:
    thread = own_thread(user, thread_id)
    user = for_agent(c, user, thread.datasource_id)
    refs = _attachments(user, body.attachments)
    message = clean_user_text(body.message).strip()
    if not message:
        raise HTTPException(status_code=422, detail="message is empty")
    if re.search(r"\b(?:wk_|op_)[A-Za-z0-9_-]{20,}\b", message):
        raise HTTPException(status_code=422, detail="Enter passkeys in the access or approval form.")
    record(request, user, "chat.message", thread_id, {"chars": len(message), "attachments": len(refs)})
    return await _stream(request, thread_id, user, thread.datasource_id, message=message, attachments=refs)


@router.post("/{thread_id}/resume")
@limiter.limit(lambda: cfg.get_settings().ask_rate_limit)
async def resume(request: Request, thread_id: str, body: ResumeIn, user: UserCtx = Asker,
                 c: Container = Depends(get_container), _a: Any = Depends(require_agent)) -> EventSourceResponse:
    thread = own_thread(user, thread_id)
    user = for_agent(c, user, thread.datasource_id)
    payload = body.payload.model_dump(exclude_none=True)
    if not payload:
        raise HTTPException(status_code=422, detail="empty resume payload")
    record(request, user, "chat.resume", thread_id, {"approved": payload.get("approved"), "keys": sorted(payload)})
    return await _stream(request, thread_id, user, thread.datasource_id, resume=payload)


@router.post("/{thread_id}/cancel")
def cancel(request: Request, thread_id: str, user: UserCtx = Asker) -> dict:
    own_thread(user, thread_id)
    cancelled = request.app.state.runs.cancel(thread_id)
    if cancelled:
        record(request, user, "chat.cancel", thread_id)
    return {"cancelled": cancelled}
