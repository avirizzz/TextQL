"""Shared dependencies and per-run context for the agent graph."""
from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any

import structlog
from langgraph.config import get_stream_writer

from app.agent.events import AgentEvent, EventType, ev
from app.agent.llm import ModelRouter
from app.config import Settings
from app.core.types import UserCtx
from app.db.models import TableSchema
from app.db.registry import DatasourceRegistry
from app.db.sandbox import SandboxManager
from app.memory.store import MemoryService
from app.retrieval.docs import SchemaDocs
from app.retrieval.search import Retriever
from app.security.rbac import allowed_tables

log = structlog.get_logger()
ShellRunner = Callable[[str], Awaitable[str]]


@dataclass
class AgentDeps:
    settings: Settings
    registry: DatasourceRegistry
    retriever: Retriever
    memory: MemoryService
    sandboxes: SandboxManager
    docs: dict[str, SchemaDocs]
    session_factory: Callable[[], Any]
    shell_factory: Callable[[UserCtx, str], ShellRunner | None] | None = None  # optional shell hook


@dataclass
class RunCtx:
    """Per-run (not checkpointed) context: identity, LLM router with usage, timing."""

    deps: AgentDeps
    user: UserCtx
    ds_id: str
    thread_id: str
    run_id: str
    llm: ModelRouter
    t0: float = field(default_factory=time.monotonic)
    finished: bool = False
    retries: int = 0
    intent: str | None = None
    sql: str | None = None
    error: str | None = None
    status: str = "ok"
    _schema: list[TableSchema] | None = None

    @property
    def settings(self) -> Settings:
        return self.deps.settings

    @property
    def acl(self) -> set[str] | None:
        return allowed_tables(self.user)

    def schema(self, refresh: bool = False) -> list[TableSchema]:
        """Schema of the datasource restricted to the user's table ACL."""
        if self._schema is None or refresh:
            schemas, _ = self.deps.registry.schema(self.ds_id, self.user, refresh=refresh)
            acl = self.acl
            if acl is not None:
                schemas = [s.model_copy(update={"foreign_keys": [k for k in s.foreign_keys if k.ref_table in acl]})
                           for s in schemas if s.name in acl]
            self._schema = schemas
        return self._schema

    def dialect(self) -> str:
        return self.deps.registry.get(self.ds_id, self.user).dialect

    def shell_runner(self) -> ShellRunner | None:
        d = self.deps
        if d.shell_factory is not None:
            return d.shell_factory(self.user, self.ds_id)
        try:
            from app.shell.session import ShellSession

            return ShellSession(self.user, d.registry, d.sandboxes, None, self.ds_id).run_command
        except Exception as exc:  # noqa: BLE001  # shell module is optional
            log.info("shell_unavailable", error=type(exc).__name__)
            return None


current_run: ContextVar[RunCtx | None] = ContextVar("current_run", default=None)


def run_ctx() -> RunCtx:
    ctx = current_run.get()
    if ctx is None:
        raise RuntimeError("no active agent run")
    return ctx


def emit(type_: EventType, **data: Any) -> None:
    """Send a custom stream event to the service (no-op outside a graph run)."""
    try:
        get_stream_writer()(ev(type_, **data))
    except RuntimeError:
        pass


def is_event(obj: Any) -> bool:
    return isinstance(obj, AgentEvent)
