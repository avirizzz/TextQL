"""Append-only, hash-chained audit log."""
from __future__ import annotations

import hashlib
import json
import threading
from datetime import datetime
from typing import Any, Protocol

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.store.models import AuditEvent, utcnow

GENESIS = "0" * 64
_SENSITIVE = ("password", "passwd", "token", "secret", "api_key", "apikey", "authorization", "cookie", "csrf")
_lock = threading.Lock()


class _UserLike(Protocol):
    id: int
    username: str


def scrub(value: Any) -> Any:
    """Recursively redact values whose key looks secret-bearing."""
    if isinstance(value, dict):
        return {
            str(k): "[redacted]" if any(m in str(k).lower() for m in _SENSITIVE) else scrub(v)
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple, set)):
        return [scrub(v) for v in value]
    return value


def _digest(prev: str, ts: datetime, user_id: int | None, username: str, action: str, target: str,
            detail: Any, ip: str | None) -> str:
    body = {"ts": ts.isoformat(), "user_id": user_id, "username": username, "action": action,
            "target": target, "detail": detail, "ip": ip}
    canon = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True, default=str)
    return hashlib.sha256((prev + canon).encode()).hexdigest()


def audit(s: Session, action: str, *, user: _UserLike | None = None, target: str = "",
          detail: dict[str, Any] | None = None, ip: str | None = None) -> AuditEvent:
    # Round-trip through JSON so the hashed form equals what the DB returns
    clean = json.loads(json.dumps(scrub(detail or {}), default=str))
    ts = utcnow()
    uid, uname = (user.id, user.username) if user is not None else (None, "")
    with _lock:
        prev = s.scalar(select(AuditEvent.hash).order_by(AuditEvent.id.desc()).limit(1)) or GENESIS
        ev = AuditEvent(ts=ts, user_id=uid, username=uname, action=action, target=target[:255],
                        detail=clean, ip=ip, prev_hash=prev,
                        hash=_digest(prev, ts, uid, uname, action, target[:255], clean, ip))
        s.add(ev)
        s.flush()
    return ev


def list_audit(s: Session, limit: int = 100, action: str | None = None) -> list[AuditEvent]:
    q = select(AuditEvent).order_by(AuditEvent.id.desc())
    if action:
        q = q.where(AuditEvent.action == action)
    return list(s.scalars(q.limit(max(1, min(limit, 1000)))))


def verify_chain(s: Session) -> tuple[bool, int | None]:
    """Return (ok, id of the first broken/missing row)."""
    prev, last_id = GENESIS, 0
    for ev in s.scalars(select(AuditEvent).order_by(AuditEvent.id)):
        expected = _digest(ev.prev_hash, ev.ts, ev.user_id, ev.username, ev.action, ev.target,
                           ev.detail, ev.ip)
        if ev.prev_hash != prev or ev.hash != expected:
            return False, ev.id
        prev, last_id = ev.hash, ev.id
    try:  # AUTOINCREMENT high-water mark exposes deleted tail rows
        seq = s.execute(text("SELECT seq FROM sqlite_sequence WHERE name='audit_events'")).scalar()
    except Exception:
        seq = None
    if seq is not None and seq > last_id:
        return False, last_id + 1
    return True, None
