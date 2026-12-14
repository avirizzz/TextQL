"""Shared FastAPI dependencies and helpers (no `from __future__ import annotations`: slowapi wraps endpoints)."""
from collections.abc import Callable
from typing import Any

from fastapi import Depends, HTTPException, Request, WebSocket
from sqlalchemy.orm import Session

from app.bootstrap import Container
from app.core.types import Datasource, UserCtx
from app.db.introspect import apply_docs
from app.db.models import TableSchema
from app.security.audit import audit
from app.security.auth import get_current_user
from app.security.rbac import has_perm
from app.store.db import session_scope


def get_container(conn: Request) -> Container:
    c = conn.app.state.container
    if c is None:
        raise HTTPException(status_code=503, detail="service starting")
    return c


def agent_or_none(conn: Request) -> Any:
    return conn.app.state.agent


def require_agent(conn: Request) -> Any:
    agent = conn.app.state.agent
    if agent is None:
        raise HTTPException(status_code=503, detail="agent unavailable")
    return agent


def require_perm(perm: str) -> Callable[..., UserCtx]:
    def dep(user: UserCtx = Depends(get_current_user)) -> UserCtx:
        if not has_perm(user, perm):
            raise HTTPException(status_code=403, detail="insufficient permissions")
        return user

    return dep


def client_ip(conn: Request | WebSocket) -> str | None:
    return conn.client.host if conn.client else None


def record(conn: Request | WebSocket, user: UserCtx | None, action: str, target: str = "",
           detail: dict[str, Any] | None = None, s: Session | None = None) -> None:
    """Append an audit event (own transaction unless a session is passed)."""
    if s is not None:
        audit(s, action, user=user, target=target, detail=detail, ip=client_ip(conn))
        return
    with session_scope() as sess:
        audit(sess, action, user=user, target=target, detail=detail, ip=client_ip(conn))


def get_ds(c: Container, ds_id: str, user: UserCtx) -> Datasource:
    try:
        return c.registry.get(ds_id, user)
    except KeyError:
        raise HTTPException(status_code=404, detail="datasource not found") from None
    except PermissionError:
        raise HTTPException(status_code=403, detail="no access to this datasource") from None


def schema_for(c: Container, ds_id: str, user: UserCtx, refresh: bool = False) -> tuple[list[TableSchema], str]:
    """User-filtered schema with docs (descriptions, pii flags) applied."""
    schemas, fingerprint = c.registry.schema(ds_id, user, refresh=refresh)
    docs = c.docs.get(ds_id)
    return (apply_docs(schemas, {"tables": docs.tables}) if docs else schemas), fingerprint


def pii_columns(schemas: list[TableSchema]) -> set[str]:
    return {col.name for t in schemas for col in t.columns if col.pii}
