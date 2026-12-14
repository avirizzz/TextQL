"""Helpers shared by the sandbox and upload routers."""
import re
from pathlib import Path

import structlog
from fastapi import HTTPException, UploadFile
from sqlalchemy import make_url

from app.api.deps import get_ds
from app.bootstrap import Container, _primaries, index_datasource
from app.core.types import UserCtx
from app.db.sandbox import SandboxError, SandboxInfo
from app.multimodal import documents
from app.multimodal.uploads import UploadError

log = structlog.get_logger()


def own_sandbox(c: Container, sandbox_id: str, user: UserCtx) -> SandboxInfo:
    """Sandbox the user owns (admins: any); 404 hides other users' sandboxes."""
    if c.enterprise:
        get_ds(c, sandbox_id, user)
    try:
        info = c.sandboxes.get(sandbox_id)
    except (SandboxError, ValueError):
        raise HTTPException(status_code=404, detail="sandbox not found") from None
    if info.owner != user.username and user.role != "admin":
        raise HTTPException(status_code=404, detail="sandbox not found")
    return info


def sandbox_error(exc: Exception) -> HTTPException:
    return HTTPException(status_code=400, detail=str(exc)[:300] or "sandbox operation failed")


def upload_error(exc: UploadError) -> HTTPException:
    msg = str(exc)
    code = 413 if "larger" in msg else 415 if "type not allowed" in msg else 400
    return HTTPException(status_code=code, detail=msg)


def refresh(c: Container, sandbox_id: str) -> None:
    """Drop cached engines/schema and reindex after a structural change."""
    c.registry.invalidate(sandbox_id)
    try:
        index_datasource(c, sandbox_id)
    except Exception as exc:  # noqa: BLE001 - search quality must not fail the write
        log.warning("reindex_failed", ds=sandbox_id, error=str(exc))


async def read_limited(file: UploadFile, max_mb: int) -> bytes:
    limit = max_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(status_code=413, detail=f"file larger than {max_mb} MB")
    return data


def primary_path(c: Container, ds_id: str) -> Path:
    url = make_url(_primaries(c.settings)[ds_id][1])
    if url.get_backend_name() != "sqlite" or not url.database:
        raise HTTPException(status_code=400, detail="only SQLite sources can be cloned")
    return Path(url.database)


def table_from_filename(name: str) -> str:
    stem = re.sub(r"\.[^.]*$", "", name)
    return documents.sanitize_identifiers([stem or "data"])[0]


def import_into(c: Container, user: UserCtx, sandbox_id: str, path: Path, table: str) -> int:
    """Read a csv/xlsx file and create `table` in a writable sandbox engine."""
    try:
        columns, rows = documents.read_table(path)
        rows_in = documents.import_table(c.registry.engine(sandbox_id, user, write=True), table, columns, rows)
    except (ValueError, PermissionError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)[:300]) from None
    refresh(c, sandbox_id)
    return rows_in
