from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote

from sqlalchemy import Engine, create_engine, event, make_url
from sqlalchemy.pool import ConnectionPoolEntry, NullPool, PoolProxiedConnection

from app.config import get_settings
from app.db.sqlite_safety import install_guards


def sqlite_url(path: Path) -> str:
    return "sqlite:///" + quote(str(path.resolve()), safe="/:")


def get_engine(url: str, *, readonly: bool = True) -> Engine:
    parsed = make_url(url)
    backend = parsed.get_backend_name()
    options = {"textql_readonly": readonly}
    if backend == "sqlite":
        if not parsed.database or parsed.database == ":memory:" or parsed.query or parsed.host:
            raise ValueError("Expected a SQLite file URL without connection options")
        uri = Path(unquote(parsed.database)).resolve().as_uri() + ("?mode=ro" if readonly else "?mode=rw")

        def connect() -> sqlite3.Connection:
            db = sqlite3.connect(uri, uri=True, check_same_thread=False, timeout=0, cached_statements=0)
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA foreign_keys=ON")
            for option in ("SQLITE_DBCONFIG_DQS_DDL", "SQLITE_DBCONFIG_DQS_DML"):
                flag = getattr(sqlite3, option, None)
                if flag is not None:
                    db.setconfig(flag, False)
            return db

        engine = create_engine("sqlite://", creator=connect, poolclass=NullPool, execution_options=options)

        # SQLAlchemy probes read_uncommitted before the first checkout.
        @event.listens_for(engine, "checkout")
        def guard(db: sqlite3.Connection, record: ConnectionPoolEntry, proxy: PoolProxiedConnection) -> None:
            install_guards(db, allow_writes=not readonly)

        return engine

    if backend not in {"postgres", "postgresql", "mysql"}:
        raise ValueError("Unsupported database")
    mysql = backend == "mysql"
    parsed = parsed.set(drivername="mysql+pymysql" if mysql else "postgresql+psycopg")
    engine = create_engine(parsed, poolclass=NullPool, execution_options=options)
    timeout_ms = max(1, int(get_settings().sql_timeout_s * 1000))

    @event.listens_for(engine, "connect")
    def configure(db: Any, record: ConnectionPoolEntry) -> None:
        with db.cursor() as cursor:
            if mysql:
                if readonly:
                    cursor.execute("SET SESSION TRANSACTION READ ONLY")
                cursor.execute(f"SET SESSION max_execution_time = {timeout_ms}")
            else:
                if readonly:
                    cursor.execute("SET default_transaction_read_only = on")
                cursor.execute(f"SET statement_timeout = {timeout_ms}")
        db.commit()

    return engine
