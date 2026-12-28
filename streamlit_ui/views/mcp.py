"""MCP integration: connection info, write proposals, activity and access tokens."""
import json

import pandas as pd
import streamlit as st

from lib.state import api, guard
from lib.ui import header


def _proposals(a) -> None:
    rows = guard(a.get, "/api/mcp/proposals", default=[]) or []
    pending = [p for p in rows if p.get("status") == "pending"]
    st.caption(f"{len(pending)} pending of {len(rows)}")
    for p in pending:
        with st.container(border=True):
            st.markdown(f"**{p.get('kind', 'write')}** on `{p.get('datasource_id', '')}` · {p.get('id', '')[:8]}")
            st.code(p.get("sql") or json.dumps(p, indent=1, default=str)[:1500], language="sql")
            c1, c2, _ = st.columns([1, 1, 5])
            if a.can("write") and c1.button("Approve", key=f"ap{p['id']}", type="primary"):
                if guard(a.post, f"/api/mcp/proposals/{p['id']}/approve") is not None:
                    st.rerun()
            if a.can("write") and c2.button("Reject", key=f"rj{p['id']}"):
                if guard(a.post, f"/api/mcp/proposals/{p['id']}/reject") is not None:
                    st.rerun()
    done = [p for p in rows if p.get("status") != "pending"]
    if done:
        with st.expander("History"):
            st.dataframe(pd.DataFrame(done).drop(columns=["sql"], errors="ignore"), hide_index=True,
                         width="stretch")


def _tokens(a) -> None:
    if not a.can("users"):
        st.caption("Admin only.")
        return
    with st.form("tok"):
        name = st.text_input("Token name", max_chars=80)
        days = st.number_input("Valid days", 1, 365, 30)
        if st.form_submit_button("Create token") and name.strip():
            if t := guard(a.post, "/api/mcp/tokens", {"name": name.strip(), "days": int(days)}):
                st.warning("Copy it now; it is shown once.")
                st.code(t.get("token") or json.dumps(t), language=None)
    rows = guard(a.get, "/api/mcp/tokens", default=[]) or []
    for t in rows:
        c1, c2 = st.columns([5, 1])
        c1.write(f"{t.get('name')} · expires {str(t.get('expires_at'))[:10]} · {t.get('status', '')}")
        if c2.button("Revoke", key=f"rv{t['id']}") and guard(a.post, f"/api/mcp/tokens/{t['id']}/revoke") is not None:
            st.rerun()


def page() -> None:
    header(
        'MCP // Integrations',
        'MCP integrations',
        'Connect Claude and other clients; review proposed writes, activity and tokens.',
    )
    a = api()
    info = guard(a.get, "/api/mcp/info") or {}
    t1, t2, t3, t4 = st.tabs(["Connect", "Write proposals", "Activity", "Tokens"])
    with t1:
        st.caption("Tools: " + ", ".join(info.get("tools", [])))
        st.markdown("**stdio config**")
        st.code(json.dumps(info.get("config", {}), indent=2), language="json")
        st.markdown("**HTTP endpoint**")
        st.json(info.get("http", {}))
    with t2:
        _proposals(a)
    with t3:
        rows = guard(a.get, "/api/mcp/activity", default=[]) or []
        if rows:
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        else:
            st.caption("No activity.")
    with t4:
        _tokens(a)
