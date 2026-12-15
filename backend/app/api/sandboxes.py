"""Sandbox lifecycle: templates, create/clone/import, snapshots, restore, export, delete."""
import re

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import PlainTextResponse
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_container, get_ds, record, require_perm
from app.api.sandbox_support import (
    import_into, own_sandbox, primary_path, read_limited, refresh, sandbox_error, table_from_filename, upload_error,
)
from app.api.schemas import NAME, RestoreIn, SandboxClone, SandboxCreate, SnapshotIn
from app.bootstrap import Container
from app.core.types import UserCtx
from app.db.sandbox import SandboxError, SandboxInfo, SnapshotInfo, TemplateInfo
from app.workspaces.catalog import PROFILES
from app.multimodal.uploads import UploadError, resolve, save_upload

router = APIRouter(prefix="/sandboxes", tags=["sandboxes"], dependencies=[Depends(require_perm("sandbox"))])
User = Depends(require_perm("sandbox"))
Cont = Depends(get_container)


@router.get("/templates", response_model=list[TemplateInfo])
def templates(c: Container = Cont) -> list[TemplateInfo]:
    return [t for t in c.sandboxes.list_templates() if not c.enterprise or t.id in PROFILES]


@router.get("", response_model=list[SandboxInfo])
def list_sandboxes(user: UserCtx = User, c: Container = Cont) -> list[SandboxInfo]:
    return c.enterprise.for_owner(user.username) if c.enterprise else c.sandboxes.list(
        None if user.role == "admin" else user.username,
    )


@router.post("", response_model=SandboxInfo, status_code=201)
def create(request: Request, body: SandboxCreate, user: UserCtx = User, c: Container = Cont) -> SandboxInfo:
    if c.enterprise:
        raise HTTPException(status_code=409, detail="These workspaces are managed for you.")
    try:
        info = c.sandboxes.create(user.username, body.name, body.template)
    except (SandboxError, ValueError) as exc:
        raise sandbox_error(exc) from None
    record(request, user, "sandbox.create", info.id, {"template": body.template})
    return info


@router.post("/clone", response_model=SandboxInfo, status_code=201)
def clone(request: Request, body: SandboxClone, user: UserCtx = User, c: Container = Cont) -> SandboxInfo:
    if c.enterprise:
        raise HTTPException(status_code=409, detail="These workspaces are managed for you.")
    ds = get_ds(c, body.source_id, user)
    if ds.kind == "primary":
        if user.allowed_tables is not None:  # a full copy would bypass the table ACL
            raise HTTPException(status_code=403, detail="table-restricted users cannot clone a primary source")
        source = primary_path(c, ds.id)
    try:
        if ds.kind != "primary":
            source = c.sandboxes.db_path(own_sandbox(c, ds.id, user).id)
        info = c.sandboxes.clone_db(user.username, body.name, source)
    except (SandboxError, ValueError) as exc:
        raise sandbox_error(exc) from None
    record(request, user, "sandbox.clone", info.id, {"source": ds.id})
    return info


@router.post("/import", response_model=SandboxInfo, status_code=201)
async def import_file(request: Request, file: UploadFile, name: str = Form(max_length=60, pattern=NAME),
                      user: UserCtx = User, c: Container = Cont) -> SandboxInfo:
    if c.enterprise:
        raise HTTPException(status_code=409, detail="These workspaces are managed for you.")
    ext = (file.filename or "").rsplit(".", 1)[-1].lower()
    if ext not in {"sql", "sqlite", "csv", "xlsx"}:
        raise HTTPException(status_code=415, detail="import supports .sql, .sqlite, .csv and .xlsx")
    data = await read_limited(file, c.settings.max_upload_mb)
    return await run_in_threadpool(_import, request, c, user, file.filename or f"upload.{ext}", name, ext, data)


def _import(request: Request, c: Container, user: UserCtx, filename: str, name: str, ext: str,
            data: bytes) -> SandboxInfo:
    try:
        path = resolve(user.id, save_upload(user.id, filename, data).id)
    except UploadError as exc:
        raise upload_error(exc) from None
    info: SandboxInfo | None = None
    try:
        if ext == "sql":
            info = c.sandboxes.create_from_sql(user.username, name, path.read_text(encoding="utf-8"))
        elif ext == "sqlite":
            info = c.sandboxes.clone_db(user.username, name, path)
        else:
            info = c.sandboxes.create(user.username, name, "blank")
            import_into(c, user, info.id, path, table_from_filename(filename))
            info = c.sandboxes.get(info.id)
    except (SandboxError, ValueError) as exc:
        raise sandbox_error(exc) from None
    except HTTPException:
        if info is not None:  # don't keep a half-imported sandbox
            c.sandboxes.delete(info.id)
        raise
    refresh(c, info.id)
    record(request, user, "sandbox.import", info.id, {"type": ext, "bytes": len(data)})
    return info


@router.delete("/{sandbox_id}", status_code=204)
def delete(request: Request, sandbox_id: str, user: UserCtx = User, c: Container = Cont) -> Response:
    if c.enterprise:
        raise HTTPException(status_code=409, detail="These workspaces are managed for you.")
    info = own_sandbox(c, sandbox_id, user)
    c.registry.invalidate(info.id)
    try:
        c.sandboxes.delete(info.id)
    except (SandboxError, OSError) as exc:
        raise sandbox_error(exc) from None
    record(request, user, "sandbox.delete", info.id)
    return Response(status_code=204)


@router.post("/{sandbox_id}/snapshots", response_model=SnapshotInfo, status_code=201)
def snapshot(request: Request, sandbox_id: str, body: SnapshotIn, user: UserCtx = User,
             c: Container = Cont) -> SnapshotInfo:
    info = own_sandbox(c, sandbox_id, user)
    try:
        snap = c.sandboxes.snapshot(info.id, body.label)
    except (SandboxError, OSError) as exc:
        raise sandbox_error(exc) from None
    record(request, user, "sandbox.snapshot", info.id, {"snapshot": snap.id})
    return snap


@router.post("/{sandbox_id}/restore", status_code=204)
def restore(request: Request, sandbox_id: str, body: RestoreIn, user: UserCtx = User,
            c: Container = Cont) -> Response:
    info = own_sandbox(c, sandbox_id, user)
    if c.enterprise:
        raise HTTPException(status_code=409, detail="Snapshot restore requires workspace maintenance.")
    c.registry.invalidate(info.id)  # release open connections before the file is replaced
    try:
        c.sandboxes.restore(info.id, body.snapshot_id)
    except (SandboxError, OSError) as exc:
        raise sandbox_error(exc) from None
    refresh(c, info.id)
    record(request, user, "sandbox.restore", info.id, {"snapshot": body.snapshot_id})
    return Response(status_code=204)


@router.get("/{sandbox_id}/export")
def export(request: Request, sandbox_id: str, user: UserCtx = User, c: Container = Cont) -> PlainTextResponse:
    info = own_sandbox(c, sandbox_id, user)
    try:
        sql = c.sandboxes.export_sql(info.id)
    except (SandboxError, OSError) as exc:
        raise sandbox_error(exc) from None
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", info.name).strip("._")[:60] or info.id
    record(request, user, "sandbox.export", info.id)
    return PlainTextResponse(sql, media_type="text/sql", headers={
        "Content-Disposition": f'attachment; filename="{safe}.sql"', "X-Content-Type-Options": "nosniff"})
