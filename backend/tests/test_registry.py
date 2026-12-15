from pathlib import Path

import pytest
from sqlalchemy.exc import DBAPIError

from app.core.types import UserCtx
from app.db.connection import sqlite_url
from app.db.registry import DatasourceRegistry


@pytest.fixture
def registry(database: Path) -> DatasourceRegistry:
    sandboxes = [("sandbox-a", "Alice sandbox", "alice"), ("sandbox-b", "Bob sandbox", "bob")]
    return DatasourceRegistry(
        {"shop": ("Shop", sqlite_url(database), "Sales data")},
        lambda ds_id: sqlite_url(database) if ds_id in {"sandbox-a", "sandbox-b"} else None,
        lambda owner: [item for item in sandboxes if owner is None or item[2] == owner],
    )


def test_listing_and_ownership(registry: DatasourceRegistry) -> None:
    alice = UserCtx(id=1, username="alice", role="analyst")
    admin = UserCtx(id=2, username="admin", role="admin")
    assert {ds.id for ds in registry.list(alice)} == {"shop", "sandbox-a"}
    assert {ds.id for ds in registry.list(admin)} == {"shop", "sandbox-a", "sandbox-b"}
    assert registry.get("shop", alice).readonly
    assert registry.get("sandbox-b", admin).owner == "bob"
    with pytest.raises(PermissionError):
        registry.get("sandbox-b", alice)
    with pytest.raises(KeyError):
        registry.get("missing", admin)


def test_write_access_checks_before_cache(registry: DatasourceRegistry) -> None:
    admin = UserCtx(id=1, username="admin", role="admin")
    analyst = UserCtx(id=2, username="alice", role="analyst")
    viewer = UserCtx(id=2, username="alice", role="viewer")
    assert registry.engine("sandbox-a", admin, write=True) is registry.engine("sandbox-a", analyst, write=True)
    assert registry.engine("sandbox-a", analyst) is not registry.engine("sandbox-a", analyst, write=True)
    with pytest.raises(PermissionError):
        registry.engine("shop", admin, write=True)
    with pytest.raises(PermissionError):
        registry.engine("sandbox-a", viewer, write=True)
    with pytest.raises(PermissionError):
        registry.engine("sandbox-b", analyst)
    with registry.engine("sandbox-a", viewer).connect() as conn, pytest.raises(DBAPIError):
        conn.exec_driver_sql("DELETE FROM sales")


def test_schema_cache_and_invalidation(registry: DatasourceRegistry) -> None:
    alice = UserCtx(id=1, username="alice", role="analyst")
    limited = UserCtx(id=2, username="alice", role="viewer", allowed_tables=["sales"])
    schemas, fingerprint = registry.schema("sandbox-a", limited)
    assert [s.name for s in schemas] == ["sales"] and not schemas[0].foreign_keys
    schemas[0].columns.clear()
    assert registry.schema("sandbox-a", limited)[0][0].columns
    all_schemas, all_fingerprint = registry.schema("sandbox-a", alice)
    assert len(all_schemas) > 1 and all_fingerprint != fingerprint
    previous = registry.engine("sandbox-a", alice)
    with registry.engine("sandbox-a", alice, write=True).begin() as conn:
        conn.exec_driver_sql("CREATE TABLE another(id INT)")
    assert "another" not in {table.name for table in registry.schema("sandbox-a", alice)[0]}
    registry.invalidate("sandbox-a")
    assert registry.engine("sandbox-a", alice) is not previous
    assert "another" in {table.name for table in registry.schema("sandbox-a", alice)[0]}
