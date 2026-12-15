"""Builds the shared singletons used by the API, the eval runner and the shell."""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

import structlog

from app.config import Settings, get_settings
from app.core.types import UserCtx
from app.db.factory import make_manager
from app.db.registry import DatasourceRegistry
from app.db.sandbox import SandboxError, SandboxManager
from app.memory.store import MemoryService, open_store
from app.retrieval.docs import SchemaDocs, load_docs
from app.retrieval.search import Retriever
from app.store.db import init_db
from app.workspaces.catalog import PROFILES, EnterpriseCatalog

if TYPE_CHECKING:
    from app.agent.service import AgentService

log = structlog.get_logger()
SYSTEM_USER = UserCtx(id=0, username="system", role="admin")


@dataclass
class Container:
    settings: Settings
    registry: DatasourceRegistry
    sandboxes: SandboxManager
    retriever: Retriever
    memory: MemoryService
    enterprise: EnterpriseCatalog | None = None
    docs: dict[str, SchemaDocs] = field(default_factory=dict)  # ds_id -> docs (sandboxes have none)


def _primaries(s: Settings) -> dict[str, tuple[str, str, str]]:
    out = {"retail": ("Retail Ops", s.primary_db_url, "Synthetic retail & operations warehouse (18 tables)")}
    school = Path(s.school_db_url.removeprefix("sqlite:///"))
    if school.exists():
        out["school"] = ("School", s.school_db_url, "Small students/courses database")
    return out


def _vector_store(s: Settings) -> Any:
    """Pinecone store when a key is set; any failure degrades to lexical search."""
    if not (s.pinecone_api_key and s.pinecone_api_key.get_secret_value()):
        return None
    try:
        from app.retrieval.vectors import PineconeStore

        return PineconeStore(s.pinecone_api_key.get_secret_value(), s.pinecone_index,
                             s.pinecone_cloud, s.pinecone_region)
    except Exception as exc:  # noqa: BLE001
        log.warning("pinecone_unavailable", error=type(exc).__name__, detail=str(exc)[:200])
        return None


def build_container(settings: Settings | None = None, *, use_embeddings: bool = True,
                    enterprise_workspaces: bool = False) -> Container:
    s = settings or get_settings()
    init_db(s.app_db_url)
    catalog = EnterpriseCatalog(s) if enterprise_workspaces else None
    mgr = catalog.sandboxes if catalog else make_manager(
        s, s.sandboxes_dir, max_per_user=s.max_sandboxes_per_user,
    )

    def sandbox_url(sid: str) -> str | None:
        try:
            mgr.get(sid)
            return mgr.db_url(sid)
        except (SandboxError, ValueError):
            return None

    def sandbox_list(owner: str | None) -> list[tuple[str, str, str]]:
        if catalog and owner:
            rows = catalog.for_owner(owner)
        else:
            rows = mgr.list(owner)
        for row in rows:
            if catalog and row.template in PROFILES:
                registry.register_workspace(row.id, row.template, PROFILES[row.template][1])
        return [(sb.id, sb.name, sb.owner) for sb in rows]

    registry = DatasourceRegistry({} if catalog else _primaries(s), sandbox_url, sandbox_list, bool(catalog),
                                  mgr.dialect)
    docs = {"retail": load_docs(s.data_dir / "schema_docs.yaml")}
    return Container(
        settings=s, registry=registry, sandboxes=mgr,
        retriever=Retriever(s.retrieval_dir, _vector_store(s) if use_embeddings else None),
        memory=MemoryService(open_store(s.memory_db)), docs=docs, enterprise=catalog,
    )


def index_datasource(c: Container, ds_id: str, user: UserCtx = SYSTEM_USER) -> bool:
    """(Re)index one datasource; cheap no-op when its schema fingerprint is unchanged."""
    schemas, fingerprint = c.registry.schema(ds_id, user, refresh=True)
    return c.retriever.index_datasource(ds_id, schemas, c.docs.get(ds_id), fingerprint)


def index_primaries(c: Container) -> bool:
    ready = True
    for ds in c.registry.list(SYSTEM_USER):
        if ds.kind == "primary":
            try:
                index_datasource(c, ds.id)
            except Exception as exc:  # noqa: BLE001 - one bad source must not block startup
                ready = False
                log.warning("index_failed", ds=ds.id, error=type(exc).__name__)
    return ready


@asynccontextmanager
async def open_agent(c: Container) -> AsyncIterator[AgentService]:
    """AgentService bound to a persistent AsyncSqliteSaver checkpointer."""
    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

    from app.agent.deps import AgentDeps
    from app.agent.service import AgentService
    from app.store.db import session_scope

    async with AsyncSqliteSaver.from_conn_string(str(c.settings.checkpoint_db)) as saver:
        deps = AgentDeps(settings=c.settings, registry=c.registry, retriever=c.retriever, memory=c.memory,
                         sandboxes=c.sandboxes, docs=c.docs, session_factory=session_scope)
        yield AgentService(deps, saver)
