import os
import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine

from app.config import Settings
from app.db import connection
from app.db.connection import get_engine, sqlite_url
from app.db.introspect import get_schema
from app.db.models import TableSchema
from app.tools import sql_exec

# Tests must not read the developer's real backend/.env (passwords, DB URLs, API keys)
Settings.model_config["env_file"] = None
os.environ["SSH_PORT"] = "0"  # no test binds the developer's SSH port


@pytest.fixture
def b2_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    settings = Settings(var_dir=tmp_path / "var")
    monkeypatch.setattr(connection, "get_settings", lambda: settings)
    monkeypatch.setattr("app.db.introspect.get_settings", lambda: settings)
    monkeypatch.setattr(sql_exec, "get_settings", lambda: settings)
    return settings


@pytest.fixture
def database(tmp_path: Path) -> Path:
    path = tmp_path / "shop #%.sqlite"
    db = sqlite3.connect(path)
    try:
        db.executescript("""
            CREATE TABLE shops(id INTEGER PRIMARY KEY, name TEXT NOT NULL);
            CREATE TABLE sales(id INTEGER PRIMARY KEY, shop_id INTEGER REFERENCES shops(id),
                               amount REAL, receipt BLOB);
            CREATE TABLE private_notes(note TEXT);
            CREATE VIEW public_names AS SELECT name FROM shops;
            CREATE VIEW note_alias AS SELECT note FROM private_notes;
            INSERT INTO shops VALUES (1, 'North'), (2, 'South');
            INSERT INTO sales VALUES (1, 1, 10.5, X'00FF'), (2, 1, 15, NULL), (3, 2, 20, NULL);
            INSERT INTO private_notes VALUES ('internal');
        """)
    finally:
        db.close()
    return path


@pytest.fixture
def engine(database: Path, b2_settings: Settings) -> Iterator[Engine]:
    readonly = get_engine(sqlite_url(database))
    try:
        yield readonly
    finally:
        readonly.dispose()


@pytest.fixture
def write_engine(database: Path, b2_settings: Settings) -> Iterator[Engine]:
    writable = get_engine(sqlite_url(database), readonly=False)
    try:
        yield writable
    finally:
        writable.dispose()


@pytest.fixture
def schema(engine: Engine) -> list[TableSchema]:
    return get_schema(engine)
