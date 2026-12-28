"""SSH listener on loopback: TextQL login, database console only. No OS shell, files or forwarding."""
from __future__ import annotations

import asyncio
import os
import uuid
from pathlib import Path
from typing import Any

import asyncssh
import structlog
from cachetools import TTLCache

from app.config import Settings
from app.core.types import UserCtx
from app.security.audit import audit
from app.security.auth import authenticate, to_ctx
from app.security.rbac import has_perm
from app.shell.session import ShellSession
from app.sshd.console import Console
from app.store.db import session_scope

log = structlog.get_logger()
HOST = "127.0.0.1"
MAX_SESSIONS_PER_USER = 4
MAX_FAILURES = 5  # per user name, per five minutes


def _host_key(path: Path) -> asyncssh.SSHKey:
    """Stable server identity, created once and readable only by the owner."""
    if not path.exists():
        data = asyncssh.generate_private_key("ssh-ed25519").export_private_key()
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as handle:
            handle.write(data)
    return asyncssh.read_private_key(str(path))


def _audit(action: str, user: UserCtx | None, target: str, ip: str, detail: dict | None = None) -> None:
    with session_scope() as s:
        audit(s, action, user=user, target=target[:64], detail=detail, ip=ip)


class Gate:
    """Password login against TextQL accounts, with a failure limit."""

    def __init__(self) -> None:
        self.failures: TTLCache[str, int] = TTLCache(maxsize=1024, ttl=300)

    def check(self, username: str, password: str, ip: str) -> UserCtx | None:
        name = username[:64]
        if self.failures.get(name, 0) >= MAX_FAILURES:
            return None
        with session_scope() as s:
            row = authenticate(s, name, password)
            user = to_ctx(row) if row is not None else None
        if user is None or not has_perm(user, "terminal"):
            self.failures[name] = self.failures.get(name, 0) + 1
            _audit("ssh.login_failed", user, name, ip)
            return None
        self.failures.pop(name, None)
        user = user.model_copy(update={"approval_session": f"ssh-{uuid.uuid4().hex}"})
        _audit("ssh.login", user, name, ip)
        return user


class _Server(asyncssh.SSHServer):
    """Forwarding, tunnels and subsystems stay at asyncssh's default: refused."""

    def __init__(self, gate: Gate) -> None:
        self.gate = gate
        self.conn: asyncssh.SSHServerConnection | None = None

    def connection_made(self, conn: asyncssh.SSHServerConnection) -> None:
        self.conn = conn

    def password_auth_supported(self) -> bool:
        return True

    async def validate_password(self, username: str, password: str) -> bool:
        assert self.conn is not None
        ip = str((self.conn.get_extra_info("peername") or ("",))[0])
        user = await asyncio.to_thread(self.gate.check, username, password, ip)
        if user is not None:
            self.conn.set_extra_info(textql_user=user, textql_ip=ip)
        return user is not None


async def _serve(process: asyncssh.SSHServerProcess, state: Any) -> None:
    user: UserCtx = process.get_extra_info("textql_user")
    ip: str = process.get_extra_info("textql_ip")
    counts, c = state.terminal_counts, state.container
    if process.command is not None or process.subsystem is not None:
        process.stderr.write("TextQL offers an interactive database console only.\n")
        process.exit(1)
        return
    if counts.get(user.id, 0) >= MAX_SESSIONS_PER_USER:
        process.stderr.write("Too many terminals are open.\n")
        process.exit(1)
        return

    def on_audit(action: str, detail: dict[str, Any]) -> None:
        safe = {k: v for k, v in detail.items() if k not in {"line", "sql", "error"}}
        _audit(action, user, str(detail.get("ds") or ""), ip, safe)

    shell = ShellSession(user, c.registry, c.sandboxes, state.agent, on_audit=on_audit, settings=c.settings,
                         docs=c.docs, plain=process.term_type is None)
    counts[user.id] = counts.get(user.id, 0) + 1
    try:
        await Console(process, shell).run()
    except TimeoutError:
        process.stdout.write("\nTerminal closed after inactivity.\n")
    except (asyncssh.DisconnectError, ConnectionError):
        pass
    finally:
        counts[user.id] -= 1
        if counts[user.id] <= 0:
            del counts[user.id]
        process.exit(0)


async def start_ssh(state: Any, settings: Settings) -> asyncssh.SSHAcceptor | None:
    if not settings.ssh_port:
        return None
    gate = Gate()
    try:
        acceptor = await asyncssh.listen(
            HOST, settings.ssh_port, server_factory=lambda: _Server(gate),
            server_host_keys=[_host_key(settings.var_dir / "ssh_host_ed25519")],
            process_factory=lambda process: _serve(process, state),
            public_key_auth=False, kbdint_auth=False, gss_host=None, login_timeout=60, max_auth_tries=3,
            agent_forwarding=False, x11_forwarding=False, max_line_length=4096,
        )
    except OSError as exc:
        log.warning("ssh_listen_failed", port=settings.ssh_port, error=str(exc))
        return None
    log.info("ssh_listening", host=HOST, port=settings.ssh_port)
    return acceptor
