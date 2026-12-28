"""Workspace connection and access banner."""
from __future__ import annotations

from app.core.types import Datasource, UserCtx
from app.shell.ansi import Style


def handshake(ds: Datasource, user: UserCtx, st: Style) -> list[str]:
    return [st.dim(f"Opening TextQL database console for {ds.id}…"),
            f"Authorized as {st.green(user.username)}.", ""]


def motd(ds: Datasource, user: UserCtx, tables: int, st: Style) -> list[str]:
    can_write = ds.kind == "sandbox" and user.can_write
    mode = st.green("sandbox (read/write, every write needs approval)") if can_write else st.cyan("read-only")
    return [
        st.bold(f"Welcome to TextQL shell on {ds.name}"),
        f"  datasource : {ds.id} ({ds.kind})",
        f"  engine     : {ds.dialect}",
        f"  tables     : {tables}",
        f"  access     : {mode}",
        "  writes     : " + ("need a one-time passkey" if can_write and ds.workspace_profile
                            else "require approval: type 'yes' to apply" if can_write
                            else "not possible here; create a sandbox to experiment"),
        st.dim("  Type 'help' for commands, 'exit' to disconnect."),
        "",
    ]
