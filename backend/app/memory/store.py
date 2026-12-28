"""LangGraph SqliteStore-backed memory service."""
from __future__ import annotations

import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import structlog
from langgraph.store.base import BaseStore
from langgraph.store.sqlite import SqliteStore
from pydantic import BaseModel, Field, field_validator

from app.core.types import Dialect
from app.retrieval.docs import TextIndex

log = structlog.get_logger()
MAX_EPISODES, MAX_PROCEDURES, MAX_ITEMS, INSTRUCTIONS_MAX = 500, 100, 10_000, 500


def open_store(path: Path) -> BaseStore:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
    store = SqliteStore(conn)
    store.setup()
    return store


class UserPrefs(BaseModel):
    verbosity: Literal["brief", "normal", "detailed"] = "normal"
    chart_preference: Literal["auto", "bar", "line", "pie", "table"] = "auto"
    default_datasource: str | None = None
    dialect: Dialect = "sqlite"
    show_trace: bool = True
    custom_instructions: str = ""

    @field_validator("custom_instructions")
    @classmethod
    def _trim(cls, v: str) -> str:
        return v[:INSTRUCTIONS_MAX]


class Episode(BaseModel):
    question: str
    sql: str | None = None
    success: bool
    error: str | None = None
    feedback: Literal["up", "down"] | None = None
    note: str | None = None
    ts: datetime = Field(default_factory=lambda: datetime.now(UTC))


def _ts_key() -> str:
    # Sortable key: time prefix plus random suffix
    return f"{datetime.now(UTC):%Y%m%d%H%M%S%f}-{uuid.uuid4().hex[:6]}"


def procedure_scope(ds_id: str, user_id: int) -> str:
    # Corrections are private: one user's note never enters another user's prompt
    return f"{ds_id}:u{user_id}"


class MemoryService:
    def __init__(self, store: BaseStore) -> None:
        self.store = store

    def _all(self, ns: tuple[str, ...]) -> list[Any]:
        return self.store.search(ns, limit=MAX_ITEMS)

    def _rank(self, items: list[Any], field: str, query: str, k: int) -> list[Any]:
        if not items:
            return []
        hits = TextIndex([str(i.value.get(field, "")) for i in items]).rank(query)
        return [items[i] for i, _ in hits[:k]]

    def _trim_oldest(self, ns: tuple[str, ...], cap: int) -> None:
        items = sorted(self._all(ns), key=lambda i: i.key)
        for item in items[: max(0, len(items) - cap)]:
            self.store.delete(ns, item.key)

    # ---- preferences ----
    def get_prefs(self, user_id: int) -> UserPrefs:
        item = self.store.get(("users", str(user_id), "prefs"), "prefs")
        if item is None:
            return UserPrefs()
        try:
            return UserPrefs.model_validate(item.value)
        except ValueError:
            log.warning("prefs_invalid", user_id=user_id)
            return UserPrefs()

    def set_prefs(self, user_id: int, prefs: UserPrefs) -> None:
        self.store.put(("users", str(user_id), "prefs"), "prefs", prefs.model_dump())

    # ---- facts ----
    def remember_fact(self, user_id: int, text: str, source: str = "chat") -> str:
        key = _ts_key()
        self.store.put(("users", str(user_id), "facts"), key,
                       {"text": text, "source": source, "ts": datetime.now(UTC).isoformat()})
        return key

    def recall_facts(self, user_id: int, query: str, k: int = 5) -> list[str]:
        items = self._all(("users", str(user_id), "facts"))
        return [i.value["text"] for i in self._rank(items, "text", query, k)]

    def list_facts(self, user_id: int) -> list[dict]:
        items = sorted(self._all(("users", str(user_id), "facts")), key=lambda i: i.key)
        return [{"key": i.key, **i.value} for i in items]

    def forget_fact(self, user_id: int, key: str) -> None:
        self.store.delete(("users", str(user_id), "facts"), key)

    # ---- episodes ----
    def record_episode(self, ds_id: str, ep: Episode) -> str:
        ns, key = ("episodes", ds_id), _ts_key()
        self.store.put(ns, key, ep.model_dump(mode="json"))
        self._trim_oldest(ns, MAX_EPISODES)
        return key

    def recall_episodes(self, ds_id: str, question: str, k: int = 3) -> list[Episode]:
        items = self._rank(self._all(("episodes", ds_id)), "question", question, k)
        return [Episode.model_validate(i.value) for i in items]

    # ---- procedures ----
    def add_procedure(self, ds_id: str, rule: str, source: str = "feedback") -> None:
        ns = ("procedures", ds_id)
        if any(i.value.get("rule") == rule for i in self._all(ns)):
            return
        self.store.put(ns, _ts_key(), {"rule": rule, "source": source})
        self._trim_oldest(ns, MAX_PROCEDURES)

    def get_procedures(self, ds_id: str, k: int = 10) -> list[str]:
        items = sorted(self._all(("procedures", ds_id)), key=lambda i: i.key, reverse=True)
        return [i.value["rule"] for i in items[:k]]
