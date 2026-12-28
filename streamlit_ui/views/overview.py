"""Overview: hero, workspace cards, capability strip."""
from html import escape

import streamlit as st

from lib.state import api, guard, workspaces
from lib.ui import chips, header

PROFILE = {"workforce": "Enterprise · Workforce", "client_ops": "Enterprise · Client Ops"}
BLURB = {
    "workforce": "Employees, access requests, equipment and cases. Passkey-unlocked employee agent.",
    "client_ops": "Clients, incidents, assets, work orders and service targets.",
}
CAPS = [
    ("SQL", "Read-only guard", "sqlglot SELECT/WITH check, read-only connection, timeout and row cap."),
    ("OK", "Approval-gated writes", "Every write is previewed and approved by a human first."),
    ("LOG", "Audit trail", "Every mutation is recorded in a verifiable, hash-chained log."),
    ("ER", "Schema & lineage", "Browse tables, keys, sample rows and an ER diagram."),
    ("MCP", "MCP server", "Use governed workspaces from Claude and other MCP clients."),
    ("DB", "Project workspaces", "Turn requirements into a schema and a working database."),
]


def page() -> None:
    a = api()
    u = a.user or {}
    header("TextQL // Ask anything", f"Welcome back, {u.get('username', 'there')}",
           "Ask a question, investigate an issue, or prepare a change for your approval.")
    items = workspaces()
    st.markdown("##### Workspaces")
    if not items:
        st.info("No workspaces visible to this account.")
    for row in range(0, len(items), 3):
        cols = st.columns(3)
        for col, d in zip(cols, items[row:row + 3], strict=False):
            prof = d.get("workspace_profile")
            tags = chips([(PROFILE.get(prof, "Project workspace"), "red"), (d["dialect"], ""), (d["kind"], "")])
            col.markdown(
                f'<div class="card"><h4>{escape(d["name"])}</h4>{tags}'
                f'<p>{escape(BLURB.get(prof, "Agent-built project database."))}</p></div>',
                unsafe_allow_html=True,
            )
            if col.button("Open workspace", key=f"open{d['id']}", width="stretch"):
                st.session_state["ds_goto"] = d["id"]
                st.switch_page(st.session_state["pages"]["workspace"])
    st.markdown("##### Platform")
    cols = st.columns(3)
    for i, (ico, name, text) in enumerate(CAPS):
        cols[i % 3].markdown(
            f'<div class="cap"><div class="ico">{ico}</div><div><b>{name}</b><span>{text}</span></div></div>',
            unsafe_allow_html=True,
        )
    info = guard(a.get, "/api/mcp/info", default={}) or {}
    if info:
        st.markdown("##### MCP")
        st.markdown(chips([("connected" if info.get("tools") else "idle", "ok"),
                           (f"{len(info.get('tools', []))} tools", "")]), unsafe_allow_html=True)
