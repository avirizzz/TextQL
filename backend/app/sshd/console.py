"""One SSH connection: read lines, run them in the database console, write the output."""
from __future__ import annotations

import asyncio
from collections import deque
from time import monotonic
from typing import Any

import asyncssh

from app.core.types import UserCtx
from app.security.auth import to_ctx
from app.shell.render import MAX_OUTPUT_BYTES
from app.shell.session import MAX_LINE, ShellSession
from app.store.db import session_scope
from app.store.repo import get_user
from app.workspaces.access import AccessError, unlock

IDLE_SECONDS = 300
RATE_WINDOW = 60
MAX_LINES = 90


def _current(user: UserCtx) -> UserCtx | None:
    """Re-read the account on every line, so disabling or demoting it takes effect at once."""
    with session_scope() as s:
        row = get_user(s, user.id)
        if row is None or row.disabled:
            return None
        return to_ctx(row).model_copy(update={"approval_session": user.approval_session})


class Console:
    def __init__(self, process: asyncssh.SSHServerProcess, shell: ShellSession) -> None:
        self.process, self.shell = process, shell
        self.arrivals: deque[float] = deque()

    def write(self, text: str) -> None:
        self.process.stdout.write(text)

    async def read(self) -> str | None:
        """One input line; '' on Ctrl-C, None when the client has gone."""
        while True:
            try:
                async with asyncio.timeout(IDLE_SECONDS):
                    line = await self.process.stdin.readline()
            except asyncssh.TerminalSizeChanged:
                continue
            except (asyncssh.BreakReceived, asyncssh.SignalReceived):
                self.shell.buf.clear()
                self.shell.pending = None
                self.write("^C\n")
                return ""
            return line.rstrip("\r\n")[: MAX_LINE + 1] if line else None

    def too_fast(self) -> bool:
        now = monotonic()
        while self.arrivals and now - self.arrivals[0] >= RATE_WINDOW:
            self.arrivals.popleft()
        self.arrivals.append(now)
        return len(self.arrivals) > MAX_LINES

    async def unlock_agent(self) -> None:
        shell = self.shell
        if shell.ds is None or shell.ds.workspace_profile != "workforce":
            self.write("unlock applies to the workforce workspace; connect to it first.\n")
            return
        echo: Any = getattr(self.process.channel, "set_echo", None)
        if echo:
            echo(False)
        try:
            self.write("employee passkey: ")
            passkey = await self.read()
        finally:
            if echo:
                echo(True)
        self.write("\n")
        try:
            await asyncio.to_thread(unlock, shell.settings, shell.ds.id, shell.user, (passkey or "").strip())
        except AccessError as exc:
            shell.audit("shell.unlock_failed")
            self.write(f"ERROR:  {exc}\n")
            return
        shell.audit("shell.unlock")
        self.write("Employee agent unlocked for this SSH session.\n")

    async def run(self) -> None:
        self.write(await asyncio.to_thread(self.shell.banner))
        while not self.shell.closed:
            self.write(self.shell.prompt())
            line = await self.read()
            if line is None:
                return
            current = await asyncio.to_thread(_current, self.shell.user)
            if current != self.shell.user:
                self.write("\nYour access changed. Connect again.\n")
                return
            if self.too_fast():
                self.write("\nToo many commands. Connect again in a minute.\n")
                return
            if line.strip().lower() == "unlock" and not self.shell.pending:
                await self.unlock_agent()
                continue
            written = 0
            async for part in self.shell.handle(line):
                written += len(part.encode(errors="replace"))
                if written > MAX_OUTPUT_BYTES:
                    self.write("\n-- terminal output limit reached\n")
                    break
                self.write(part)
                await self.process.stdout.drain()
