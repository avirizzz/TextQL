"""Engine, schema creation and session helpers for the app DB."""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.store.models import Base

_engine: Engine | None = None
_factory: sessionmaker[Session] | None = None


def _pragmas(dbapi_conn: Any, _record: Any) -> None:
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA journal_mode=WAL")
    cur.execute("PRAGMA foreign_keys=ON")
    cur.execute("PRAGMA busy_timeout=5000")
    cur.execute("PRAGMA synchronous=NORMAL")
    cur.close()


def init_db(url: str) -> Engine:
    """Create (or re-point to) the app DB and ensure all tables exist."""
    global _engine, _factory
    if _engine is not None:
        _engine.dispose()
    kwargs: dict[str, Any] = {"connect_args": {"check_same_thread": False}}
    if url.endswith(":memory:") or url in ("sqlite://", "sqlite:///"):
        kwargs["poolclass"] = StaticPool
    _engine = create_engine(url, **kwargs)
    event.listen(_engine, "connect", _pragmas)
    Base.metadata.create_all(_engine)
    _factory = sessionmaker(_engine, expire_on_commit=False)
    return _engine


def get_engine() -> Engine:
    if _engine is None:
        raise RuntimeError("init_db() has not been called")
    return _engine


@contextmanager
def session_scope() -> Iterator[Session]:
    """Commit on success, roll back on any error."""
    if _factory is None:
        raise RuntimeError("init_db() has not been called")
    s = _factory()
    try:
        yield s
        s.commit()
    except BaseException:
        s.rollback()
        raise
    finally:
        s.close()


def get_session() -> Iterator[Session]:
    """FastAPI dependency."""
    with session_scope() as s:
        yield s
