"""Recorded agent runs for the Studio (admin only: traces include prompts and SQL)."""
import json
import re

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import get_container, require_perm
from app.bootstrap import Container
from app.core.types import UserCtx

router = APIRouter(prefix="/traces", tags=["traces"])
Admin = Depends(require_perm("audit"))
_ID = re.compile(r"^[0-9a-f-]{36}$")


@router.get("")
def list_traces(limit: int = Query(30, ge=1, le=200), _: UserCtx = Admin, c: Container = Depends(get_container)):
    root = c.settings.var_dir / "traces"
    files = sorted(root.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:limit] if root.exists() else []
    out = []
    for f in files:
        try:
            d = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        out.append({k: d.get(k) for k in ("run_id", "question", "status", "duration_ms", "started_at",
                                          "datasource_id", "user")} | {"steps": len(d.get("steps", []))})
    return out


@router.get("/{run_id}")
def get_trace(run_id: str, _: UserCtx = Admin, c: Container = Depends(get_container)):
    path = c.settings.var_dir / "traces" / f"{run_id}.json"
    if not _ID.match(run_id) or not path.exists():
        raise HTTPException(status_code=404, detail="trace not found")
    return json.loads(path.read_text())
