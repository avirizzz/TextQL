"""Workspaces stored as real MySQL databases (one `tq_*` database each); metadata stays in a local folder."""
from __future__ import annotations

import re
import shutil
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool

from app.db.keep_tables import KEEP_ON_RESTORE
from app.db.mysql_ddl import dump_sql, load_sqlite
from app.db.sandbox import _SANDBOX_ID, _SNAPSHOT_ID, SandboxError, SandboxInfo, SandboxManager, SnapshotInfo

_DB_NAME = re.compile(r"tq_[a-z0-9_]{1,61}")
_SIZE_SQL = text("SELECT COUNT(*), COALESCE(SUM(data_length + index_length), 0) FROM information_schema.tables "
                 "WHERE table_schema = :s AND table_type = 'BASE TABLE'")


def _esc(sql: str) -> str:
    return sql.replace("%", "%%")


class MysqlSandboxManager(SandboxManager):
    dialect = "mysql"

    def __init__(self, root: Path, templates_dir: Path, server_url: str, max_per_user: int = 10,
                 max_mb: int = 200) -> None:
        super().__init__(root, templates_dir, max_per_user, max_mb)
        url = make_url(server_url)
        if not url.drivername.startswith("mysql"):
            raise SandboxError("MYSQL_URL must be a mysql URL")
        self._server = url.set(drivername="mysql+pymysql", database=None)

    # --- names and connections -------------------------------------------------
    def db_name(self, sandbox_id: str) -> str:
        if not _SANDBOX_ID.fullmatch(sandbox_id):
            raise SandboxError("Invalid sandbox ID")
        return "tq_" + sandbox_id[4:].replace("-", "_")

    def _snapshot_db(self, sandbox_id: str, snapshot_id: str) -> str:
        if not _SNAPSHOT_ID.fullmatch(snapshot_id):
            raise SandboxError("Invalid snapshot ID")
        return f"{self.db_name(sandbox_id)}_s{snapshot_id}"

    def _url(self, database: str | None = None) -> URL:
        if database is not None and not _DB_NAME.fullmatch(database):
            raise SandboxError("Invalid database name")
        return self._server.set(database=database)

    def db_url(self, sandbox_id: str) -> str:
        self._folder(sandbox_id)
        return self._url(self.db_name(sandbox_id)).render_as_string(hide_password=False)

    def db_path(self, sandbox_id: str) -> Path:
        raise SandboxError("MySQL workspaces have no database file")

    def _engine(self, database: str | None = None) -> Engine:
        return create_engine(self._url(database), poolclass=NullPool)

    @contextmanager
    def _server_conn(self, database: str | None = None) -> Iterator:
        engine = self._engine(database)
        try:
            with engine.connect() as conn:
                conn.exec_driver_sql("SET SESSION max_execution_time = 60000")
                yield conn
                conn.commit()
        except SQLAlchemyError as exc:
            raise SandboxError(f"MySQL error: {getattr(exc, 'orig', exc)}") from exc
        finally:
            engine.dispose()

    def _drop(self, database: str) -> None:
        with self._server_conn() as conn:
            conn.exec_driver_sql(f"DROP DATABASE IF EXISTS `{self._url(database).database}`")

    def _new_db(self, database: str) -> None:
        with self._server_conn() as conn:
            conn.exec_driver_sql(f"CREATE DATABASE `{self._url(database).database}` CHARACTER SET utf8mb4")

    # --- scripts (SQLite-flavoured, validated, then converted) ----------------
    def _load_script(self, database: str, sql: str) -> None:
        with TemporaryDirectory(dir=self.root) as scratch:
            path = Path(scratch) / "script.sqlite"
            self._run_script(path, sql)
            self._load_file(database, path)

    def _load_file(self, database: str, path: Path) -> None:
        try:
            with self._server_conn(database) as conn:
                load_sqlite(conn, path)
        except sqlite3.Error as exc:
            raise SandboxError(f"Cannot read SQLite data: {exc}") from exc

    def check_script(self, sql: str) -> None:
        """Dry-run a design in a throw-away database so only a build that works is offered."""
        scratch = f"tq_chk_{token_hex(4)}"
        self._new_db(scratch)
        try:
            self._load_script(scratch, sql)
        finally:
            self._drop(scratch)

    def apply_script(self, sandbox_id: str, sql: str) -> SandboxInfo:
        with self._locked():
            self._folder(sandbox_id)
            self._load_script(self.db_name(sandbox_id), sql)
        return self.get(sandbox_id)

    # --- info ------------------------------------------------------------------
    def _stats(self, database: str) -> tuple[int, int]:
        with self._server_conn() as conn:
            tables, size = conn.execute(_SIZE_SQL, {"s": database}).one()
        return int(tables), int(size)

    def _fill(self, info: SandboxInfo) -> SandboxInfo:
        tables, size = self._stats(self.db_name(info.id))
        return info.model_copy(update={"tables": tables, "size_bytes": size})

    def list(self, owner: str | None = None) -> list[SandboxInfo]:
        with self._locked():
            return [self._fill(i) for i in self._metadata() if owner is None or i.owner == owner]

    def get(self, sandbox_id: str) -> SandboxInfo:
        with self._locked():
            return self._fill(self._read_meta(self._folder(sandbox_id)))

    # --- create / delete ---------------------------------------------------------
    def _create_db(self, owner: str, name: str, template: str, populate: Callable[[str], None]) -> SandboxInfo:
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40].rstrip("-") or "sandbox"
        with self._locked(), TemporaryDirectory(dir=self.root) as staging:
            if sum(info.owner == owner for info in self._metadata()) >= self.max_per_user:
                raise SandboxError("Sandbox count limit reached")
            sid = f"sbx-{slug}-{token_hex(3)}"
            while (self.root / sid).exists():
                sid = f"sbx-{slug}-{token_hex(3)}"
            database = self.db_name(sid)
            self._new_db(database)
            try:
                populate(database)
                _, size = self._stats(database)
                self._check_size(size)
                folder = Path(staging)
                info = self._fill(SandboxInfo(id=sid, name=name, template=template, owner=owner,
                                              created_at=datetime.now(UTC), size_bytes=0, tables=0))
                self._write_meta(folder, info)
                folder.rename(self.root / sid)
            except BaseException:
                self._drop(database)
                raise
            return info

    def create(self, owner: str, name: str, template: str = "starter") -> SandboxInfo:
        item = next((t for t in self._templates() if t.id == template), None)
        if item is None:
            raise SandboxError("Unknown sandbox template")
        if item.file is not None and not re.fullmatch(r"[a-zA-Z0-9_-]+\.sql", item.file):
            raise SandboxError("Invalid sandbox template file")
        sql = self._file(self.templates_dir / item.file).read_text(encoding="utf-8") if item.file else ""
        return self._create_db(owner, name, template, lambda db: self._load_script(db, sql))

    def create_from_sql(self, owner: str, name: str, sql_text: str) -> SandboxInfo:
        return self._create_db(owner, name, "sql", lambda db: self._load_script(db, sql_text))

    def clone_db(self, owner: str, name: str, source_path: Path) -> SandboxInfo:
        return self._create_db(owner, name, "clone", lambda db: self._load_file(db, source_path))

    def delete(self, sandbox_id: str) -> None:
        with self._locked():
            folder = self._folder(sandbox_id)
            info = self._read_meta(folder)
            for snap in info.snapshots:
                self._drop(self._snapshot_db(sandbox_id, snap.id))
            self._drop(self.db_name(sandbox_id))
            shutil.rmtree(folder)

    # --- snapshots ---------------------------------------------------------------
    def _copy_db(self, source: str, target: str, keep: frozenset[str] = frozenset()) -> None:
        """Replace everything in `target` with the tables and rows of `source` (keys and FKs kept)."""
        with self._server_conn(target) as conn:
            conn.exec_driver_sql("SET SESSION FOREIGN_KEY_CHECKS = 0")
            names = [r[0] for r in conn.execute(text(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = :s "
                "AND table_type = 'BASE TABLE' ORDER BY table_name"), {"s": source}) if r[0] not in keep]
            old = [r[0] for r in conn.execute(text(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = :s"), {"s": target})
                   if r[0] not in keep]
            for table in old:
                conn.exec_driver_sql(f"DROP TABLE IF EXISTS `{table}`")
            for table in names:
                ddl = conn.exec_driver_sql(f"SHOW CREATE TABLE `{source}`.`{table}`").fetchone()[1]
                conn.exec_driver_sql(_esc(ddl))
            for table in names:
                conn.exec_driver_sql(f"INSERT INTO `{table}` SELECT * FROM `{source}`.`{table}`")
            conn.exec_driver_sql("SET SESSION FOREIGN_KEY_CHECKS = 1")

    def snapshot(self, sandbox_id: str, label: str = "") -> SnapshotInfo:
        with self._locked():
            folder = self._folder(sandbox_id)
            info = self._read_meta(folder)
            snapshot_id = token_hex(6)
            target = self._snapshot_db(sandbox_id, snapshot_id)
            self._new_db(target)
            try:
                self._copy_db(self.db_name(sandbox_id), target)
                _, size = self._stats(target)
                self._check_size(size)
                snap = SnapshotInfo(id=snapshot_id, label=label, created_at=datetime.now(UTC), size_bytes=size)
                info.snapshots.append(snap)
                self._write_meta(folder, info)
            except BaseException:
                self._drop(target)
                raise
            return snap

    def restore(self, sandbox_id: str, snapshot_id: str) -> None:
        with self._locked():
            info = self._read_meta(self._folder(sandbox_id))
            if snapshot_id not in {s.id for s in info.snapshots}:
                raise SandboxError("Snapshot not found")
            self._copy_db(self._snapshot_db(sandbox_id, snapshot_id), self.db_name(sandbox_id), KEEP_ON_RESTORE)

    def export_sql(self, sandbox_id: str) -> str:
        with self._locked():
            self._folder(sandbox_id)
            database = self.db_name(sandbox_id)
            with self._server_conn(database) as conn:
                return dump_sql(conn, database)
