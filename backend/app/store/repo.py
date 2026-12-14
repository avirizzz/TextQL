"""Plain data-access functions; each takes a Session and never commits."""
from __future__ import annotations

import secrets
import uuid
from collections import Counter
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.security.passwords import hash_password
from app.store.models import Feedback, Run, Thread, User, utcnow

ROLES = ("admin", "analyst", "viewer")
OK_STATUSES = {"ok", "success", "completed", "done"}
ERR_STATUSES = {"error", "failed", "blocked", "rejected"}


# users
def create_user(
    s: Session, username: str, password: str, role: str = "viewer", allowed_tables: list[str] | None = None
) -> User:
    if role not in ROLES:
        raise ValueError(f"invalid role: {role}")
    username = username.strip()
    if not username or len(username) > 64:
        raise ValueError("username must be 1-64 characters")
    if get_user_by_username(s, username):
        raise ValueError("username already exists")
    u = User(username=username, password_hash=hash_password(password), role=role, allowed_tables=allowed_tables)
    s.add(u)
    s.flush()
    return u


def get_user(s: Session, user_id: int) -> User | None:
    return s.get(User, user_id)


def get_user_by_username(s: Session, username: str) -> User | None:
    return s.scalar(select(User).where(User.username == username.strip()))


def list_users(s: Session) -> list[User]:
    return list(s.scalars(select(User).order_by(User.id)))


_USER_FIELDS = {"role", "disabled", "allowed_tables", "password"}


def update_user(s: Session, user_id: int, **fields: Any) -> User | None:
    """Update role/disabled/allowed_tables/password; unknown fields raise."""
    u = s.get(User, user_id)
    if u is None:
        return None
    if set(fields) - _USER_FIELDS:
        raise ValueError(f"cannot update: {sorted(set(fields) - _USER_FIELDS)}")
    if "role" in fields:
        if fields["role"] not in ROLES:
            raise ValueError(f"invalid role: {fields['role']}")
        u.role = fields["role"]
    if "password" in fields:
        u.password_hash = hash_password(fields["password"])
    if "disabled" in fields:
        u.disabled = bool(fields["disabled"])
    if "allowed_tables" in fields:
        u.allowed_tables = fields["allowed_tables"]
    s.flush()
    return u


def ensure_admin(s: Session, settings: Settings) -> str | None:
    """Create the first admin; return the generated password (shown once) or None."""
    if s.scalar(select(User.id).where(User.role == "admin").limit(1)) is not None:
        return None
    configured = settings.admin_password.get_secret_value() if settings.admin_password else ""
    password = configured or secrets.token_urlsafe(16)
    name = settings.admin_username
    existing = get_user_by_username(s, name)
    if existing:  # username taken by a non-admin: promote and reset
        update_user(s, existing.id, role="admin", disabled=False, password=password)
    else:
        create_user(s, name, password, role="admin")
    return None if configured else password


# threads
def create_thread(s: Session, user_id: int, datasource_id: str, title: str = "New chat") -> Thread:
    t = Thread(id=str(uuid.uuid4()), user_id=user_id, datasource_id=datasource_id, title=title[:200])
    s.add(t)
    s.flush()
    return t


def list_threads(s: Session, user_id: int) -> list[Thread]:
    q = select(Thread).where(Thread.user_id == user_id).order_by(Thread.updated_at.desc())
    return list(s.scalars(q))


def get_thread(s: Session, user_id: int, thread_id: str) -> Thread | None:
    t = s.get(Thread, thread_id)
    return t if t is not None and t.user_id == user_id else None


def rename_thread(s: Session, user_id: int, thread_id: str, title: str) -> Thread | None:
    t = get_thread(s, user_id, thread_id)
    if t:
        t.title, t.updated_at = title.strip()[:200] or t.title, utcnow()
        s.flush()
    return t


def delete_thread(s: Session, user_id: int, thread_id: str) -> bool:
    t = get_thread(s, user_id, thread_id)
    if t is None:
        return False
    s.delete(t)
    s.flush()
    return True


def touch_thread(s: Session, thread_id: str) -> None:
    t = s.get(Thread, thread_id)
    if t:
        t.updated_at = utcnow()
        s.flush()


# runs
def start_run(
    s: Session, user_id: int, datasource_id: str, question: str, thread_id: str | None = None,
    run_id: str | None = None,
) -> Run:
    r = Run(id=run_id or str(uuid.uuid4()), user_id=user_id, datasource_id=datasource_id,
            question=question, thread_id=thread_id, status="running")
    s.add(r)
    s.flush()
    return r


_RUN_FIELDS = {"status", "sql", "error", "intent", "tokens_in", "tokens_out", "cost_usd", "latency_ms",
               "retries", "models"}


def finish_run(s: Session, run_id: str, **fields: Any) -> Run | None:
    r = s.get(Run, run_id)
    if r is None:
        return None
    if set(fields) - _RUN_FIELDS:
        raise ValueError(f"unknown run fields: {sorted(set(fields) - _RUN_FIELDS)}")
    for k, v in fields.items():
        setattr(r, k, v)
    if "status" not in fields and r.status == "running":
        r.status = "ok"
    if r.latency_ms is None:
        r.latency_ms = int((utcnow() - r.created_at).total_seconds() * 1000)
    s.flush()
    return r


def list_runs(s: Session, user_id: int | None = None, limit: int = 50) -> list[Run]:
    q = select(Run).order_by(Run.created_at.desc(), Run.id)
    if user_id is not None:
        q = q.where(Run.user_id == user_id)
    return list(s.scalars(q.limit(max(1, min(limit, 1000)))))


def get_run(s: Session, run_id: str) -> Run | None:
    return s.get(Run, run_id)


# feedback
def add_feedback(s: Session, run_id: str, user_id: int, rating: str, comment: str | None = None) -> Feedback:
    if rating not in ("up", "down"):
        raise ValueError("rating must be 'up' or 'down'")
    f = Feedback(run_id=run_id, user_id=user_id, rating=rating, comment=(comment or None))
    s.add(f)
    s.flush()
    return f


# metrics
def _pct(values: list[int], q: float) -> int:
    if not values:
        return 0
    vals = sorted(values)
    idx = min(len(vals) - 1, max(0, int(round(q * (len(vals) - 1)))))
    return vals[idx]


def metrics_summary(s: Session, hours: int = 24) -> dict[str, Any]:
    since = utcnow() - timedelta(hours=max(1, hours))
    runs = list(s.scalars(select(Run).where(Run.created_at >= since).order_by(Run.created_at)))
    lat = [r.latency_ms for r in runs if r.latency_ms is not None]
    models: Counter[str] = Counter()
    for r in runs:
        m = r.models
        names = list(m.values()) if isinstance(m, dict) else (m if isinstance(m, list) else [])
        models.update(str(n) for n in names if n)
    buckets: dict[str, list[Run]] = {}
    for r in runs:
        buckets.setdefault(r.created_at.replace(minute=0, second=0, microsecond=0).isoformat() + "Z", []).append(r)
    timeline = [
        {"bucket": b, "runs": len(rs), "errors": sum(r.status in ERR_STATUSES for r in rs),
         "p95_ms": _pct([r.latency_ms for r in rs if r.latency_ms is not None], 0.95)}
        for b, rs in sorted(buckets.items())
    ]
    ok = sum(r.status in OK_STATUSES for r in runs)
    return {
        "runs": len(runs),
        "success_rate": round(ok / len(runs), 4) if runs else 0.0,
        "p50_ms": _pct(lat, 0.5),
        "p95_ms": _pct(lat, 0.95),
        "tokens_in": sum(r.tokens_in or 0 for r in runs),
        "tokens_out": sum(r.tokens_out or 0 for r in runs),
        "cost_usd": round(sum(r.cost_usd or 0.0 for r in runs), 6),
        "by_status": dict(Counter(r.status for r in runs)),
        "by_intent": dict(Counter(r.intent for r in runs if r.intent)),
        "by_model": dict(models),
        "timeline": timeline,
    }
