"""File uploads (images, documents, tables) and importing tables into an owned sandbox."""
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_container, record, require_perm
from app.api.sandbox_support import import_into, own_sandbox, read_limited, upload_error
from app.api.schemas import ImportUploadIn
from app.bootstrap import Container
from app.core.types import AttachmentRef, UserCtx
from app.multimodal.uploads import UploadError, metadata, resolve, save_upload
from app.security.ratelimit import limiter

router = APIRouter(prefix="/uploads", tags=["uploads"])
Cont = Depends(get_container)


@router.post("", response_model=AttachmentRef, status_code=201)
@limiter.limit("30/minute")
async def upload(request: Request, file: UploadFile, user: UserCtx = Depends(require_perm("upload")),
                 c: Container = Cont):
    data = await read_limited(file, c.settings.max_upload_mb)
    try:
        ref = await run_in_threadpool(save_upload, user.id, file.filename or "upload", data)
    except UploadError as exc:
        raise upload_error(exc) from None
    record(request, user, "upload.create", ref.id, {"kind": ref.kind, "bytes": len(data)})
    return ref


@router.post("/{upload_id}/import")
async def import_upload(request: Request, upload_id: str, body: ImportUploadIn,
                        user: UserCtx = Depends(require_perm("sandbox")), c: Container = Cont):
    if c.enterprise:
        raise HTTPException(status_code=409, detail="These workspaces are managed for you.")
    own_sandbox(c, body.sandbox_id, user)
    try:
        path = resolve(user.id, upload_id)
        if metadata(user.id, upload_id).get("kind") != "csv":
            raise HTTPException(status_code=415, detail="only csv/xlsx files can be imported as a table")
    except UploadError as exc:
        raise upload_error(exc) from None
    rows = await run_in_threadpool(import_into, c, user, body.sandbox_id, path, body.table)
    record(request, user, "upload.import", body.sandbox_id, {"table": body.table, "rows": rows})
    return {"rows": rows}
