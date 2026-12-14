"""Preconfigured workspaces kept separately from archived sandbox files."""
from __future__ import annotations

from collections.abc import Callable
from threading import RLock

from app.config import Settings
from app.db.sandbox import SandboxInfo, SandboxManager

PROFILES = {
    "workforce": ("Workforce Management", "People, access requests, employee cases, assets and approvals"),
    "client_ops": ("Client Operations", "Client contracts, service health, incidents and work orders"),
}
CONTROL_TABLES = frozenset({"employee_agent_passkeys", "critical_action_approvals"})


class EnterpriseCatalog:
    def __init__(self, settings: Settings) -> None:
        self.sandboxes = SandboxManager(settings.var_dir / "enterprise_workspaces", settings.templates_dir,
                                        max_per_user=len(PROFILES) + 10, max_mb=settings.max_sandbox_mb)
        self._lock = RLock()

    def for_owner(self, owner: str, provision: bool = True,
                  on_create: Callable[[SandboxInfo], None] | None = None) -> list[SandboxInfo]:
        with self._lock:
            existing = {info.template: info for info in self.sandboxes.list(owner)}
            if provision:
                for profile, (name, _) in PROFILES.items():
                    if profile not in existing:
                        info = self.sandboxes.create(owner, name, profile)
                        existing[profile] = info
                        if on_create:
                            on_create(info)
            managed = [existing[key] for key in PROFILES if key in existing]
            # databases the agent created from project requirements (after approval)
            projects = [info for info in self.sandboxes.list(owner) if info.template not in PROFILES]
            return managed + projects
