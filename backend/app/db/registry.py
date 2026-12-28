from __future__ import annotations

from collections.abc import Callable
from threading import RLock

from sqlalchemy import Engine, make_url

from app.core.types import Datasource, Dialect, UserCtx
from app.db.connection import get_engine
from app.db.introspect import get_schema, schema_fingerprint
from app.db.models import TableSchema


def _dialect(url: str) -> Dialect:
    backend = make_url(url).get_backend_name()
    if backend in ("postgres", "postgresql"):
        return "postgres"
    if backend == "mysql":
        return "mysql"
    if backend == "sqlite":
        return "sqlite"
    raise ValueError("Unsupported database")


class DatasourceRegistry:
    def __init__(self, primaries: dict[str, tuple[str, str, str]],
                 sandbox_url: Callable[[str], str | None],
                 sandbox_list: Callable[[str | None], list[tuple[str, str, str]]],
                 enterprise: bool = False, sandbox_dialect: Dialect = "sqlite") -> None:
        self._primaries = dict(primaries)
        self._url = sandbox_url
        self._sandbox_dialect = sandbox_dialect
        self._sandboxes = sandbox_list
        self._enterprise = enterprise
        self._profiles: dict[str, tuple[str, str]] = {}
        self._engines: dict[tuple[str, bool], Engine] = {}
        self._schemas: dict[str, list[TableSchema]] = {}
        self._lock = RLock()

    def _primary(self, ds_id: str) -> Datasource:
        name, url, description = self._primaries[ds_id]
        return Datasource(id=ds_id, name=name, description=description, kind="primary", dialect=_dialect(url))

    def register_workspace(self, ds_id: str, profile: str, description: str) -> None:
        self._profiles[ds_id] = (profile, description)

    def _sandbox(self, ds_id: str, name: str, owner: str, user: UserCtx) -> Datasource:
        profile, description = self._profiles.get(ds_id, (None, ""))
        return Datasource(id=ds_id, name=name, owner=owner, kind="sandbox", dialect=self._sandbox_dialect,
                          readonly=not user.can_write, workspace_profile=profile, description=description)

    def list(self, user: UserCtx) -> list[Datasource]:
        result = [self._primary(key) for key in self._primaries]
        owner = None if user.role == "admin" and not self._enterprise else user.username
        for key, name, username in self._sandboxes(owner):
            if key not in self._primaries and (owner is None or owner == username):
                result.append(self._sandbox(key, name, username, user))
        return result

    def get(self, ds_id: str, user: UserCtx) -> Datasource:
        if ds_id in self._primaries:
            return self._primary(ds_id)
        for key, name, username in self._sandboxes(None):
            if key == ds_id:
                if (self._enterprise or user.role != "admin") and username != user.username:
                    raise PermissionError("Sandbox belongs to another user")
                return self._sandbox(key, name, username, user)
        raise KeyError(ds_id)

    def location(self, ds_id: str) -> str:
        """Where the data lives: a file path (SQLite) or host/database (no credentials)."""
        url = self._primaries[ds_id][1] if ds_id in self._primaries else self._url(ds_id)
        if not url:
            return ""
        u = make_url(url)
        if u.get_backend_name() == "sqlite":
            return str(u.database or "")
        port = f":{u.port}" if u.port else ""
        return f"{u.get_backend_name()}://{u.host or 'localhost'}{port}/{u.database or ''}"

    def engine(self, ds_id: str, user: UserCtx, *, write: bool = False) -> Engine:
        with self._lock:
            source = self.get(ds_id, user)
            if write and (source.kind != "sandbox" or not user.can_write):
                raise PermissionError("Sandbox write access required")
            key = (ds_id, write)
            if key not in self._engines:
                if source.kind == "primary":
                    url = self._primaries[ds_id][1]
                else:
                    url = self._url(ds_id)
                    if url is None:
                        raise KeyError(ds_id)
                self._engines[key] = get_engine(url, readonly=not write)
            return self._engines[key]

    def schema(self, ds_id: str, user: UserCtx, refresh: bool = False) -> tuple[list[TableSchema], str]:
        with self._lock:
            engine = self.engine(ds_id, user)
            if refresh or ds_id not in self._schemas:
                self._schemas[ds_id] = get_schema(engine)
            allowed = user.allowed_tables
            result = [s.model_copy(deep=True) for s in self._schemas[ds_id]
                      if allowed is None or s.name in allowed]
            if allowed is not None:
                for schema in result:
                    schema.foreign_keys = [k for k in schema.foreign_keys if k.ref_table in allowed]
            return result, schema_fingerprint(result)

    def invalidate(self, ds_id: str) -> None:
        with self._lock:
            self._schemas.pop(ds_id, None)
            for write in (True, False):
                engine = self._engines.pop((ds_id, write), None)
                if engine is not None:
                    engine.dispose()
