"""Single-use proofs tied to a reviewed action and a signed-in operator."""
from __future__ import annotations

import hmac
from datetime import timedelta
from hashlib import sha256
from secrets import token_urlsafe
from uuid import uuid4

import structlog
from sqlalchemy import text, update
from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings
from app.core.types import UserCtx
from app.db.connection import get_engine
from app.db.sandbox import SandboxError
from app.security.audit import audit
from app.store.db import session_scope
from app.store.models import utcnow
from app.workspaces.access import AccessError, access_for, secret_digest
from app.workspaces.catalog import EnterpriseCatalog
from app.workspaces.models import ActionApproval

log = structlog.get_logger()


def _operation(user: UserCtx, action_id: str, s) -> ActionApproval:
    item = s.get(ActionApproval, action_id)
    if (item is None or item.user_id != user.id or not user.can_write or
            not user.approval_session or item.session_id != user.approval_session):
        raise AccessError("This approval is not available in your session.")
    return item


def issue_action(*, settings: Settings, user: UserCtx, datasource_id: str,
                 thread_id: str, sql: str, channel: str) -> str:
    if not user.approval_session or not user.can_write or channel not in {"database", "terminal"}:
        raise AccessError("A signed-in operator is required to approve this change.")
    identity = user.agent_access
    now = utcnow()
    item = ActionApproval(id=str(uuid4()), user_id=user.id, datasource_id=datasource_id,
                          thread_id=thread_id, session_id=user.approval_session, channel=channel,
                          action_digest=sha256(sql.encode()).hexdigest(), created_at=now,
                          expires_at=now + timedelta(minutes=15), status="pending",
                          employee_id=identity.employee_id if identity else None,
                          employee_code=identity.employee_code if identity else None,
                          agent_id=identity.employee_agent_id if identity else None)
    with session_scope() as s:
        s.add(item)
    return item.id


def make_passkey(settings: Settings, user: UserCtx, action_id: str) -> tuple[str, int]:
    raw = "op_" + token_urlsafe(18)
    with session_scope() as s:
        item = _operation(user, action_id, s)
        if item.status != "pending" or item.expires_at <= utcnow():
            raise AccessError("This approval has already been used or has expired. Ask for a new proposal.")
        if item.agent_id:
            identity = access_for(item.datasource_id, user)
            if not identity or identity.employee_agent_id != item.agent_id:
                raise AccessError("Unlock the assigned employee agent before approving.")
        now = utcnow()
        expires = min(now + timedelta(minutes=5), item.created_at + timedelta(minutes=15))
        result = s.execute(update(ActionApproval).where(
            ActionApproval.id == action_id, ActionApproval.status == "pending", ActionApproval.expires_at > now,
        ).values(key_issued_at=now, expires_at=expires, key_digest=secret_digest(settings, f"action:{item.id}", raw),
                 key_fingerprint=sha256(raw.encode()).hexdigest()[:20]))
        if result.rowcount != 1:
            raise AccessError("This approval was used or expired.")
        audit(s, "workspace.approval_key_issued", user=user, target=item.id,
              detail={"datasource_id": item.datasource_id, "channel": item.channel, "fingerprint": item.key_fingerprint})
        lifetime = int((item.expires_at - now).total_seconds())
    return raw, lifetime


def consume_action(*, settings: Settings, user: UserCtx, datasource_id: str, thread_id: str,
                   sql: str, channel: str, action_id: str, passkey: str) -> bool:
    with session_scope() as s:
        item = _operation(user, action_id, s)
        identity = user.agent_access
        received = secret_digest(settings, f"action:{action_id}", passkey)
        if (item.datasource_id != datasource_id or item.thread_id != thread_id or item.channel != channel or
                item.action_digest != sha256(sql.encode()).hexdigest() or item.key_digest is None or
                not hmac.compare_digest(item.key_digest, received) or
                item.agent_id != (identity.employee_agent_id if identity else None)):
            return False
        now = utcnow()
        result = s.execute(update(ActionApproval).where(
            ActionApproval.id == action_id, ActionApproval.status == "pending",
            ActionApproval.expires_at > now, ActionApproval.key_digest == received,
        ).values(status="consumed", consumed_at=now, key_digest=None))
        if result.rowcount != 1:
            return False
        audit(s, "workspace.approval_consumed", user=user, target=action_id,
              detail={"datasource_id": datasource_id, "channel": channel, "action_digest": item.action_digest})
    _mirror(settings, item, user)
    return True


def finish_action(*, settings: Settings, user: UserCtx, action_id: str, success: bool) -> None:
    with session_scope() as s:
        item = _operation(user, action_id, s)
        if item.status != "consumed":
            return
        item.status = "applied" if success else "failed"
        audit(s, f"workspace.action_{item.status}", user=user, target=action_id,
              detail={"datasource_id": item.datasource_id, "channel": item.channel, "action_digest": item.action_digest})
    _mirror(settings, item, user)


def _mirror(settings: Settings, item: ActionApproval, user: UserCtx) -> None:
    if item.employee_id is None or not settings.enterprise_workspaces:
        return
    try:
        manager = EnterpriseCatalog(settings).sandboxes
        info = manager.get(item.datasource_id)
        if info.owner != user.username or info.template != "workforce":
            return
        conflict = ("ON DUPLICATE KEY UPDATE status = VALUES(status)" if manager.dialect == "mysql"
                    else "ON CONFLICT(id) DO UPDATE SET status = excluded.status")
        stmt = text(f"""
            INSERT INTO critical_action_approvals (
                id, employee_id, agent_id, action_type, target_ref, action_digest,
                key_fingerprint, issued_at, expires_at, consumed_at, status
            ) VALUES (:id, :emp, :agent, :channel, :target, :digest, :fp, :issued, :expires, :consumed, :status)
            {conflict}
        """)
        params = {"id": item.id, "emp": item.employee_id, "agent": item.agent_id, "channel": item.channel,
                  "target": item.datasource_id, "digest": item.action_digest, "fp": item.key_fingerprint,
                  "issued": item.key_issued_at.isoformat(), "expires": item.expires_at.isoformat(),
                  "consumed": item.consumed_at.isoformat(), "status": item.status}
        engine = get_engine(manager.db_url(info.id), readonly=False)
        try:
            with engine.begin() as db:
                db.execute(stmt, params)
        finally:
            engine.dispose()
    except (OSError, SandboxError, SQLAlchemyError) as exc:
        log.warning("workspace_ledger_mirror_failed", action_id=item.id, error=type(exc).__name__)
