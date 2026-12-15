"""Bearer tokens for the HTTP MCP transport: random, hashed at rest, expiring, revocable."""
from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import select

from app.core.types import UserCtx
from app.security.audit import audit
from app.store.db import session_scope
from app.store.models import McpToken, utcnow

PREFIX = "tqm_"
MAX_ACTIVE = 10
MAX_DAYS = 90


class TokenError(ValueError):
    """Safe message for clients."""


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _view(t: McpToken) -> dict[str, Any]:
    now = utcnow()
    status = "revoked" if t.revoked_at else "expired" if t.expires_at <= now else "active"
    return {"id": t.id, "name": t.name, "prefix": t.prefix, "status": status, "created_by": t.created_by,
            "created_at": t.created_at.isoformat(), "expires_at": t.expires_at.isoformat(),
            "last_used_at": t.last_used_at.isoformat() if t.last_used_at else None}


def list_all() -> list[dict[str, Any]]:
    with session_scope() as s:
        return [_view(t) for t in s.scalars(select(McpToken).order_by(McpToken.created_at.desc()).limit(100))]


def create(user: UserCtx, name: str, days: int = 30) -> dict[str, Any]:
    """Return the view plus the plaintext token, which is shown once and never stored."""
    name = " ".join(name.split())[:80]
    if not name:
        raise TokenError("name required")
    days = max(1, min(int(days), MAX_DAYS))
    with session_scope() as s:
        active = [t for t in s.scalars(select(McpToken).where(McpToken.revoked_at.is_(None)))
                  if t.expires_at > utcnow()]
        if len(active) >= MAX_ACTIVE:
            raise TokenError(f"at most {MAX_ACTIVE} active tokens; revoke one first")
        raw = PREFIX + secrets.token_urlsafe(32)
        row = McpToken(id=str(uuid.uuid4()), name=name, digest=digest(raw), prefix=raw[:8],
                       created_by=user.username, expires_at=utcnow() + timedelta(days=days))
        s.add(row)
        audit(s, "mcp.token_create", user=user, target=row.id, detail={"name": name, "days": days})
        s.flush()
        return {**_view(row), "token": raw}


def revoke(user: UserCtx, token_id: str) -> dict[str, Any]:
    with session_scope() as s:
        row = s.get(McpToken, token_id[:36])
        if row is None:
            raise TokenError("unknown token")
        if row.revoked_at is None:
            row.revoked_at = utcnow()
            audit(s, "mcp.token_revoke", user=user, target=row.id, detail={"name": row.name})
        return _view(row)


def verify(raw: str) -> dict[str, Any] | None:
    """Look a presented token up by digest; None unless it is active."""
    if not raw.startswith(PREFIX) or len(raw) > 100:
        return None
    with session_scope() as s:
        row = s.scalar(select(McpToken).where(McpToken.digest == digest(raw)))
        if row is None or row.revoked_at is not None or row.expires_at <= utcnow():
            return None
        row.last_used_at = utcnow()
        return {"id": row.id, "name": row.name}
