"""Where an answer came from: workspace, tables and file/database location, plus uploaded documents."""
from __future__ import annotations

from typing import Any

from app.agent.deps import RunCtx
from app.multimodal.uploads import UploadError, resolve


def _workspace(ctx: RunCtx, ds_id: str) -> tuple[str, str]:
    try:
        name = ctx.deps.registry.get(ds_id, ctx.user).name
        return name, ctx.deps.registry.location(ds_id)
    except (KeyError, PermissionError):
        return ds_id, ""


def write_target(ctx: RunCtx, ds_id: str) -> str:
    """'Workspace (location)' for approval cards."""
    name, where = _workspace(ctx, ds_id)
    return f"{name} ({where})" if where else name


def database_sources(ctx: RunCtx, ds_id: str, tables: list[str], columns: list[str] | None = None,
                     written: str = "") -> list[dict[str, Any]]:
    """One chip per table read or changed, plus the database itself. `written` = verb ('Written'/'Created')."""
    name, where = _workspace(ctx, ds_id)
    kind = "write" if written else "table"
    cols = f" · columns: {', '.join(columns[:8])}" if columns else ""
    at = f"{written} at {where}" if written and where else where
    out = [{"kind": kind, "label": f"{name}.{t}", "detail": f"{at}{cols}".strip(" ·")} for t in tables]
    return out or [{"kind": "write" if written else "database", "label": name, "detail": at}]


def document_sources(ctx: RunCtx, attachments: list[dict]) -> list[dict[str, Any]]:
    out = []
    for item in attachments[:5]:
        if item.get("kind") != "document":
            continue
        try:
            where = str(resolve(ctx.user.id, str(item.get("id", ""))))
        except (UploadError, OSError, ValueError):
            where = "upload no longer available"
        out.append({"kind": "document", "label": str(item.get("name", "document")), "detail": where})
    return out
