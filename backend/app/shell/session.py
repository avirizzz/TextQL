"""Simulated SSH + psql/sqlite3 session. Public API: ShellSession."""
from __future__ import annotations

import asyncio
import inspect
import uuid
from collections.abc import AsyncIterator, Callable
from typing import Any

from app.config import Settings, get_settings
from app.core.types import Datasource, UserCtx
from app.retrieval.docs import SchemaDocs
from app.shell import commands as cmd
from app.shell import sqlflow
from app.shell.ansi import CLEAR, Style, clean_input
from app.shell.help import help_lines
from app.shell.render import MAX_OUTPUT_BYTES, MODES
from app.shell.ssh import handshake, motd
from app.shell.trace import trace_lines

MAX_LINE, MAX_QUERY_CHARS = 4000, 16_000
AuditFn = Callable[[str, dict[str, Any]], None]

class ShellSession:
    def __init__(self, user: UserCtx, registry: Any, sandboxes: Any, agent: Any | None = None,
                 ds_id: str | None = None, *, on_audit: AuditFn | None = None,
                 settings: Settings | None = None, plain: bool = False, agent_mode: bool = False,
                 docs: dict[str, SchemaDocs] | None = None) -> None:
        self.user, self.registry, self.sandboxes, self.agent = user, registry, sandboxes, agent
        self.on_audit = on_audit
        self.settings = settings or get_settings()
        self.docs = docs or {}
        self.agent_mode = agent_mode
        self.st = Style(not plain)
        self.nl = "\n" if plain else "\r\n"
        self.ds: Datasource | None = registry.get(ds_id, user) if ds_id else None
        self.mode, self.expanded, self.timer = "table", False, False
        self.history: list[str] = []
        self.buf: list[str] = []
        self.pending: dict[str, Any] | None = None
        self.closed = False

    def banner(self) -> str:
        if self.ds:
            lines = handshake(self.ds, self.user, self.st) + motd(self.ds, self.user, self._ntables(), self.st)
        else:
            lines = [self.st.bold("TextQL shell") + self.st.dim("  (simulated SSH + psql/sqlite3 session)"),
                     (f"Logged in as {self.st.green(self.user.username)}. Try {self.st.cyan('ls')} then "
                      f"{self.st.cyan('ssh ' + self.user.username + '@<datasource>')}; 'help' lists commands."), ""]
        return self.nl.join(lines) + self.nl

    def prompt(self) -> str:
        st = self.st
        if self.pending:
            return st.yellow("yes/no> ")
        if self.buf:
            return st.dim("...> ")
        if self.ds:
            return (st.bold(st.green(self.user.username)) + st.dim("@") + st.cyan(self.ds.id) + st.dim(":")
                    + st.yellow(self.ds.dialect) + st.bold("> "))
        return st.bold(st.green("textql")) + st.dim(":") + st.blue("~") + "$ "

    async def handle(self, line: str) -> AsyncIterator[str]:
        try:
            async for out in self._handle(line):
                yield out + self.nl
        except Exception as exc:  # noqa: BLE001 - never crash the terminal
            yield self.st.red(f"ERROR:  internal error: {type(exc).__name__}") + self.nl

    async def run_command(self, command: str) -> str:
        child = ShellSession(self.user, self.registry, self.sandboxes, None, self.ds.id if self.ds else None,
                             on_audit=self.on_audit, settings=self.settings, plain=True, agent_mode=True,
                             docs=self.docs)
        out: list[str] = []
        for ln in (command[: MAX_LINE * 5].splitlines() or [""])[:50]:
            out += [c async for c in child.handle(ln)]
        if child.buf:
            out += [c async for c in child.handle(";")]
        text = "".join(out).rstrip("\n")
        if len(text.encode()) > MAX_OUTPUT_BYTES:
            text = text.encode()[:MAX_OUTPUT_BYTES].decode(errors="ignore") + "\n-- output truncated at 64 KB"
        return text

    def audit(self, action: str, **detail: Any) -> None:
        if self.on_audit:
            try:
                self.on_audit(action, {"ds": self.ds.id if self.ds else None, "agent": self.agent_mode,
                                       **sqlflow.fmt_audit(detail)})
            except Exception:  # noqa: BLE001, S110 - optional callback must not break the shell
                pass

    def _ntables(self) -> int:
        try:
            return len(self.registry.schema(self.ds.id, self.user)[0]) if self.ds else 0
        except Exception:  # noqa: BLE001
            return 0

    async def _handle(self, raw: str) -> AsyncIterator[str]:
        if self.closed:
            return
        if len(raw) > MAX_LINE:
            yield self.st.red(f"ERROR:  line too long (max {MAX_LINE} characters)")
            return
        line = clean_input(raw).strip()
        if self.pending:
            async for out in sqlflow.apply_pending(self, line):
                yield out
            return
        if self.buf:
            if line == "\\r":
                self.buf.clear()
                yield self.st.dim("Query buffer reset.")
            elif sum(len(part) + 1 for part in self.buf) + len(line) > MAX_QUERY_CHARS:
                self.buf.clear()
                yield self.st.red(f"ERROR:  query buffer cleared (max {MAX_QUERY_CHARS} characters)")
            else:
                self.buf.append(line)
                if line.endswith(";"):
                    sql, self.buf = "\n".join(self.buf), []
                    async for out in sqlflow.run_statement(self, sql):
                        yield out
            return
        if not line or line == "\\r":
            return
        self.history = (self.history + [line])[-200:]
        self.audit("shell.command", line=line)
        async for out in self._dispatch(line):
            yield out

    async def _dispatch(self, line: str) -> AsyncIterator[str]:
        head, _, rest = line.partition(" ")
        head, rest = head.lower(), rest.strip()
        st = self.st
        if head == "ssh":
            for out in self._ssh(rest):
                yield out
        elif head in ("ls", "\\l", "\\list"):
            for out in cmd.list_datasources(self):
                yield out
        elif head == "help" or head == "\\?" or head == "?":
            for out in help_lines(self.ds is not None, st):
                yield out
        elif head == "whoami":
            for out in cmd.whoami(self):
                yield out
        elif head == "history":
            for i, h in enumerate(self.history, 1):
                yield f"{st.dim(str(i).rjust(4))}  {h}"
        elif head == "clear":
            yield "" if not st.color else CLEAR
        elif head in ("exit", "logout", "quit", "\\q", ".exit", ".quit"):
            if self.ds:
                yield st.dim(f"Connection to {self.ds.id} closed.")
                self.ds, self.buf, self.pending = None, [], None
            else:
                yield st.dim("logout")
                self.closed = True
        elif self.ds is None:
            if head in ("select", "with", "insert", "update", "delete") or head.startswith("."):
                yield st.red("ERROR:  not connected to a datasource.")
                yield st.yellow(f"HINT:   ssh {self.user.username}@<datasource>   (see 'ls')")
            else:
                yield st.red(f"textql: command not found: {head[:40]}") + st.dim("   (try 'help')")
        else:
            async for out in self._connected(head, rest, line):
                yield out

    async def _connected(self, head: str, rest: str, line: str) -> AsyncIterator[str]:
        st = self.st
        lines: list[str] = []
        if head in (".tables", "\\dt"):
            lines = cmd.tables(self)
        elif head in (".schema", "\\d"):
            lines = cmd.schema_lines(self, rest or None) if head == ".schema" or rest else cmd.tables(self)
        elif head == ".mode":
            if rest in MODES:
                self.mode = rest
                lines = [st.dim(f"output mode: {rest}")]
            else:
                lines = [st.yellow(f"usage: .mode {'|'.join(MODES)}   (current: {self.mode})")]
        elif head == "\\x":
            self.expanded = not self.expanded
            lines = [st.dim(f"Expanded display is {'on' if self.expanded else 'off'}.")]
        elif head == ".timer":
            self.timer = rest.lower() == "on" if rest else not self.timer
            lines = [st.dim(f"timer {'on' if self.timer else 'off'}")]
        elif head == ".explain":
            lines = await cmd.explain(self, rest.rstrip(";"))
        elif head == ".transpile":
            lines = cmd.transpile_lines(self, rest)
        elif head == "snapshot":
            lines = await cmd.snapshot(self, rest)
        elif head == "restore":
            lines = await cmd.restore(self, rest)
        elif head == "ask":
            async for out in self._ask(rest):
                yield out
            return
        elif head == "ssh":
            lines = [st.yellow(f"already connected to {self.ds.id if self.ds else ''}; 'exit' first")]
        elif head.startswith((".", "\\")):
            lines = [st.red(f"unknown command: {head[:40]}"), st.yellow("HINT:   type 'help'")]
        else:
            if line.endswith(";"):
                async for out in sqlflow.run_statement(self, line):
                    yield out
            else:
                self.buf.append(line)
            return
        for out in lines:
            yield out

    def _ssh(self, arg: str) -> list[str]:
        target = next((a for a in arg.split() if not a.startswith("-")), "")
        host = target.rpartition("@")[2].lower()
        if not host:
            return [self.st.yellow("usage: ssh <user>@<datasource>")]
        if self.ds:
            return [self.st.yellow(f"already connected to {self.ds.id}; 'exit' first")]
        match = next((d for d in self.registry.list(self.user) if host in (d.id.lower(), d.name.lower())), None)
        if match is None:
            return [f"ssh: Could not resolve hostname {host[:60]}: Name or service not known"]
        self.ds = match
        self.audit("shell.ssh", host=match.id)
        return handshake(match, self.user, self.st) + motd(match, self.user, self._ntables(), self.st)

    async def _ask(self, question: str) -> AsyncIterator[str]:
        st = self.st
        if self.agent_mode:
            yield st.yellow("ask is not available from the agent shell tool.")
        elif not question:
            yield st.yellow("usage: ask <question>")
        elif self.agent is None or self.ds is None:
            yield st.yellow("Manual mode: no agent is attached (LLM not configured). Write SQL directly.")
        else:
            try:
                if hasattr(self.agent, "shell_ask"):
                    stream = self.agent.shell_ask(self.user, self.ds.id, question)
                    if inspect.isawaitable(stream):
                        stream = await stream
                else:
                    stream = self.agent.astream(thread_id=f"shell-{uuid.uuid4().hex}", user=self.user,
                                                datasource_id=self.ds.id, message=question)
                async for event in stream:
                    for out in trace_lines(event, st):
                        yield out
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                yield st.red(f"agent error: {type(exc).__name__}")
