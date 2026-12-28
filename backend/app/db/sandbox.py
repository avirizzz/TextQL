from __future__ import annotations

import fcntl
import os
import re
import shutil
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
from time import monotonic

import yaml
from pydantic import BaseModel, Field, TypeAdapter

from app.db.connection import sqlite_url
from app.db.keep_tables import carry_tables
from app.db.sqlite_safety import install_guards, set_deadline

_SANDBOX_ID = re.compile(r"sbx-[a-z0-9-]{1,40}-[0-9a-f]{6}")
_SNAPSHOT_ID = re.compile(r"[0-9a-f]{12}")


class TemplateInfo(BaseModel):
    id: str
    name: str
    description: str
    icon: str = "database"


class SnapshotInfo(BaseModel):
    id: str
    label: str
    created_at: datetime
    size_bytes: int


class SandboxInfo(BaseModel):
    id: str
    name: str
    template: str
    owner: str
    created_at: datetime
    size_bytes: int
    tables: int
    snapshots: list[SnapshotInfo] = Field(default_factory=list)


class SandboxError(Exception):
    pass


class _Template(TemplateInfo):
    file: str | None


class SandboxManager:
    dialect = "sqlite"

    def __init__(self, root: Path, templates_dir: Path, max_per_user: int = 10, max_mb: int = 200) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.templates_dir = templates_dir.resolve()
        self.max_per_user = max_per_user
        self.max_bytes = max_mb * 1024 * 1024

    @contextmanager
    def _locked(self) -> Iterator[None]:
        try:
            fd = os.open(self.root, os.O_RDONLY)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX)
                yield
            finally:
                os.close(fd)
        except (OSError, sqlite3.Error, ValueError) as exc:
            if getattr(exc, "sqlite_errorcode", None) == sqlite3.SQLITE_FULL:
                raise SandboxError("Sandbox size limit exceeded") from exc
            raise SandboxError(str(exc)) from exc

    def _templates(self) -> list[_Template]:
        try:
            manifest = (self.templates_dir / "templates.yaml").read_text(encoding="utf-8")
            return TypeAdapter(list[_Template]).validate_python(yaml.safe_load(manifest))
        except (OSError, ValueError, yaml.YAMLError) as exc:
            raise SandboxError("Invalid template manifest") from exc

    def list_templates(self) -> list[TemplateInfo]:
        return [TemplateInfo(**item.model_dump(exclude={"file"})) for item in self._templates()]

    def _folder(self, sandbox_id: str) -> Path:
        if not _SANDBOX_ID.fullmatch(sandbox_id):
            raise SandboxError("Invalid sandbox ID")
        return self._directory(self.root / sandbox_id)

    @staticmethod
    def _directory(path: Path) -> Path:
        if path.is_symlink() or not path.is_dir():
            raise SandboxError("Sandbox or snapshots directory not found")
        return path

    @staticmethod
    def _file(path: Path) -> Path:
        if path.is_symlink() or not path.is_file():
            raise SandboxError("Database or metadata file not found")
        return path

    def db_path(self, sandbox_id: str) -> Path:
        return self._file(self._folder(sandbox_id) / "db.sqlite")

    def db_url(self, sandbox_id: str) -> str:
        return sqlite_url(self.db_path(sandbox_id))

    def check_script(self, sql: str) -> None:
        """Dry-run hook; SQLite designs are already checked in memory."""

    def _metadata(self) -> Iterator[SandboxInfo]:
        for folder in sorted(self.root.iterdir()):
            if _SANDBOX_ID.fullmatch(folder.name) and folder.is_dir() and not folder.is_symlink():
                yield self._read_meta(folder)

    def _read_meta(self, folder: Path) -> SandboxInfo:
        return SandboxInfo.model_validate_json(self._file(folder / "meta.json").read_bytes())

    @staticmethod
    def _write_meta(folder: Path, info: SandboxInfo) -> None:
        with TemporaryDirectory(dir=folder) as staging:
            path = Path(staging) / "meta.json"
            path.write_text(info.model_dump_json(), encoding="utf-8")
            path.replace(folder / "meta.json")

    def _check_size(self, size: int) -> None:
        if size > self.max_bytes:
            raise SandboxError("Sandbox size limit exceeded")

    @staticmethod
    def _readonly(path: Path) -> sqlite3.Connection:
        return sqlite3.connect(f"{path.absolute().as_uri()}?mode=ro", uri=True)

    def _info(self, info: SandboxInfo, path: Path) -> SandboxInfo:
        with closing(self._readonly(path)) as conn:
            tables = conn.execute(
                "SELECT count(*) FROM sqlite_master WHERE type = 'table' AND name NOT GLOB 'sqlite_*'"
            ).fetchone()[0]
        return info.model_copy(update={"tables": tables, "size_bytes": path.stat().st_size})

    def _run_script(self, path: Path, sql: str) -> None:
        with closing(sqlite3.connect(path)) as conn:
            page_size = conn.execute("PRAGMA page_size").fetchone()[0]
            conn.execute(f"PRAGMA max_page_count = {max(1, self.max_bytes // page_size)}")
            conn.execute("PRAGMA user_version = 0")
            conn.execute("PRAGMA trusted_schema = OFF")
            install_guards(conn, allow_writes=True)
            set_deadline(conn, 30)
            conn.executescript(sql)
            if conn.in_transaction:
                raise SandboxError("SQL script left a transaction open")

    def apply_script(self, sandbox_id: str, sql: str) -> SandboxInfo:
        """Run a guarded script inside an existing sandbox (e.g. build an approved design into it)."""
        with self._locked():
            self._run_script(self.db_path(sandbox_id), sql)
        return self.get(sandbox_id)

    def _copy(self, source: Path, target: Path) -> None:
        deadline = monotonic() + 30
        with closing(self._readonly(source)) as src, closing(sqlite3.connect(target)) as dst:
            src.execute("BEGIN")
            page_size = src.execute("PRAGMA page_size").fetchone()[0]
            self._check_size(src.execute("PRAGMA page_count").fetchone()[0] * page_size)

            def check(_status: int, _remaining: int, _total: int) -> None:
                if monotonic() > deadline:
                    raise SandboxError("Database backup timed out")

            src.backup(dst, pages=16, progress=check)

    def _create(
        self, owner: str, name: str, template: str, populate: Callable[[Path], None]
    ) -> SandboxInfo:
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40].rstrip("-") or "sandbox"
        with self._locked(), TemporaryDirectory(dir=self.root) as staging:
            if sum(info.owner == owner for info in self._metadata()) >= self.max_per_user:
                raise SandboxError("Sandbox count limit reached")
            sandbox_id = f"sbx-{slug}-{token_hex(3)}"
            while (self.root / sandbox_id).exists() or (self.root / sandbox_id).is_symlink():
                sandbox_id = f"sbx-{slug}-{token_hex(3)}"
            folder = Path(staging)
            db = folder / "db.sqlite"
            populate(db)
            self._check_size(db.stat().st_size)
            (folder / "snapshots").mkdir()
            info = self._info(SandboxInfo(
                id=sandbox_id, name=name, template=template, owner=owner,
                created_at=datetime.now(UTC), size_bytes=0, tables=0,
            ), db)
            self._write_meta(folder, info)
            folder.rename(self.root / sandbox_id)
            return info

    def create(self, owner: str, name: str, template: str = "starter") -> SandboxInfo:
        item = next((entry for entry in self._templates() if entry.id == template), None)
        if item is None:
            raise SandboxError("Unknown sandbox template")
        if item.file is not None and not re.fullmatch(r"[a-zA-Z0-9_-]+\.sql", item.file):
            raise SandboxError("Invalid sandbox template file")

        def populate(db: Path) -> None:
            sql = self._file(self.templates_dir / item.file).read_text(encoding="utf-8") if item.file else ""
            self._run_script(db, sql)

        return self._create(owner, name, template, populate)

    def create_from_sql(self, owner: str, name: str, sql_text: str) -> SandboxInfo:
        return self._create(owner, name, "sql", lambda db: self._run_script(db, sql_text))

    def clone_db(self, owner: str, name: str, source_path: Path) -> SandboxInfo:
        return self._create(owner, name, "clone", lambda db: self._copy(source_path, db))

    def list(self, owner: str | None = None) -> list[SandboxInfo]:
        with self._locked():
            return [self._info(info, self.db_path(info.id)) for info in self._metadata()
                    if owner is None or info.owner == owner]

    def get(self, sandbox_id: str) -> SandboxInfo:
        with self._locked():
            path = self.db_path(sandbox_id)
            return self._info(self._read_meta(path.parent), path)

    def snapshot(self, sandbox_id: str, label: str = "") -> SnapshotInfo:
        with self._locked():
            db = self.db_path(sandbox_id)
            info = self._read_meta(db.parent)
            directory = self._directory(db.parent / "snapshots")
            path = directory / f"{token_hex(6)}.sqlite"
            path.touch(exist_ok=False)
            try:
                self._copy(db, path)
                snap = SnapshotInfo(id=path.stem, label=label, created_at=datetime.now(UTC),
                                    size_bytes=path.stat().st_size)
                self._check_size(snap.size_bytes)
                info.snapshots.append(snap)
                self._write_meta(db.parent, info)
            except (SandboxError, OSError, sqlite3.Error):
                path.unlink(missing_ok=True)
                raise
            return snap

    def restore(self, sandbox_id: str, snapshot_id: str) -> None:
        if not _SNAPSHOT_ID.fullmatch(snapshot_id):
            raise SandboxError("Invalid snapshot ID")
        with self._locked():
            db = self.db_path(sandbox_id)
            source = self._file(self._directory(db.parent / "snapshots") / f"{snapshot_id}.sqlite")
            with TemporaryDirectory(dir=self.root) as scratch:
                staged = Path(scratch) / "restore.sqlite"
                self._copy(source, staged)
                carry_tables(staged, db)
                self._copy(staged, db)

    def delete(self, sandbox_id: str) -> None:
        with self._locked():
            shutil.rmtree(self._folder(sandbox_id))

    def export_sql(self, sandbox_id: str) -> str:
        with self._locked(), closing(self._readonly(self.db_path(sandbox_id))) as conn:
            return "\n".join(conn.iterdump())
