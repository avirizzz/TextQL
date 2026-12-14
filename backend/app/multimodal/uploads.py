"""Validated, per-user upload storage."""
from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.core.types import AttachmentRef

_ID = re.compile(r"^[0-9a-f]{32}$")
_IMAGES = {"png", "jpg", "jpeg", "webp", "gif"}
_TEXT = {"csv", "txt", "md", "sql"}
_KIND = {**dict.fromkeys(_IMAGES, "image"), **dict.fromkeys(("pdf", "txt", "md", "sql", "sqlite"), "document"),
         **dict.fromkeys(("csv", "xlsx"), "csv")}


class UploadError(ValueError):
    """Rejected upload."""


def _magic_ok(ext: str, data: bytes) -> bool:
    if ext == "png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in ("jpg", "jpeg"):
        return data.startswith(b"\xff\xd8\xff")
    if ext == "webp":
        return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if ext == "gif":
        return data[:6] in (b"GIF87a", b"GIF89a")
    if ext == "pdf":
        return data.startswith(b"%PDF-")
    if ext == "xlsx":
        return data.startswith(b"PK\x03\x04")
    if ext == "sqlite":
        return data.startswith(b"SQLite format 3\x00")
    if ext in _TEXT:
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            return False
        return b"\x00" not in data
    return False


def _user_dir(user_id: int) -> Path:
    return get_settings().uploads_dir / str(int(user_id))


def save_upload(user_id: int, filename: str, data: bytes) -> AttachmentRef:
    settings = get_settings()
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise UploadError(f"file larger than {settings.max_upload_mb} MB")
    name = Path(filename.replace("\\", "/")).name[:120] or "upload"
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in _KIND:
        raise UploadError("file type not allowed")
    if not data or not _magic_ok(ext, data):
        raise UploadError("file content does not match its extension")
    folder = _user_dir(user_id)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    fid, kind = uuid.uuid4().hex, _KIND[ext]
    meta = {"name": name, "kind": kind, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "ext": ext}
    for path, payload in ((folder / f"{fid}.{ext}", data), (folder / f"{fid}.json", json.dumps(meta).encode())):
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(payload)
    return AttachmentRef(id=fid, kind=kind, name=name)


def _meta(user_id: int, fid: str) -> dict[str, Any]:
    if not _ID.match(fid or ""):
        raise UploadError("invalid attachment id")
    try:
        return json.loads((_user_dir(user_id) / f"{fid}.json").read_text())
    except (OSError, ValueError):
        raise UploadError("attachment not found") from None


def metadata(user_id: int, fid: str) -> dict[str, Any]:
    return _meta(user_id, fid)


def resolve(user_id: int, fid: str) -> Path:
    path = _user_dir(user_id) / f"{fid}.{_meta(user_id, fid)['ext']}"
    if not path.is_file():
        raise UploadError("attachment not found")
    return path
