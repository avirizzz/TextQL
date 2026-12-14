"""Simulated SSH handshake and MOTD (clearly labelled as an emulation)."""
from __future__ import annotations

import base64
import hashlib

from app.core.types import Datasource, UserCtx
from app.shell.ansi import Style


def fingerprint(ds_id: str) -> str:
    digest = hashlib.sha256(f"textql-hostkey:{ds_id}".encode()).digest()
    return "SHA256:" + base64.b64encode(digest).decode().rstrip("=")


def fake_ip(ds_id: str) -> str:
    d = hashlib.sha256(ds_id.encode()).digest()
    return f"10.{d[0] % 200 + 20}.{d[1]}.{d[2] % 250 + 2}"


def handshake(ds: Datasource, user: UserCtx, st: Style) -> list[str]:
    return [
        st.dim(f"The authenticity of host '{ds.id} ({fake_ip(ds.id)})' can't be established."),
        st.dim(f"ED25519 key fingerprint is {fingerprint(ds.id)}."),
        st.dim(f"Warning: Permanently added '{ds.id}' (ED25519) to the list of known hosts."),
        f"Authenticated to {ds.id} ({fake_ip(ds.id)}:22) using \"{st.green('TextQL session')}\" as {user.username}.",
        st.yellow("[simulated] TextQL emulated shell: no real SSH connection or remote host is involved."),
        "",
    ]


def motd(ds: Datasource, user: UserCtx, tables: int, st: Style) -> list[str]:
    can_write = ds.kind == "sandbox" and user.can_write
    mode = st.green("sandbox (read/write, every write needs approval)") if can_write else st.cyan("read-only")
    return [
        st.bold(f"Welcome to TextQL shell on {ds.name}"),
        f"  datasource : {ds.id} ({ds.kind})",
        f"  engine     : {ds.dialect}",
        f"  tables     : {tables}",
        f"  access     : {mode}",
        "  writes     : " + ("require approval: type 'yes' to apply" if can_write
                            else "not possible here; create a sandbox to experiment"),
        st.dim("  Type 'help' for commands, 'exit' to disconnect."),
        "",
    ]
