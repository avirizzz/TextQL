"""Picks the workspace store: MySQL when MYSQL_URL is set, local SQLite files otherwise."""
from __future__ import annotations

from pathlib import Path

from app.config import Settings
from app.db.mysql_sandbox import MysqlSandboxManager
from app.db.sandbox import SandboxManager


def make_manager(s: Settings, root: Path, *, max_per_user: int, suffix: str = "_mysql") -> SandboxManager:
    if s.mysql_url:
        return MysqlSandboxManager(root.with_name(root.name + suffix), s.templates_dir, s.mysql_url,
                                   max_per_user, s.max_sandbox_mb)
    return SandboxManager(root, s.templates_dir, max_per_user, s.max_sandbox_mb)
