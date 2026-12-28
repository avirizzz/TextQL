"""Workspace: chat on the left, schema / SQL / results workbench beside it."""
import re
from html import escape

import streamlit as st

from lib import bench
from lib.state import api, guard, pick_workspace, schema_of
from lib.ui import chips
from views import chat, wb_results, wb_schema, wb_sql

TABS = {"Schema": wb_schema.tab, "SQL": wb_sql.tab, "Results": wb_results.tab}
HEIGHT = 600


def _gate(ds: dict) -> None:
    """Passkey unlock card for the employee-agent workspace."""
    st.markdown(
        '<div class="gate"><span class="kicker">Locked</span>'
        f'<div class="page-title">{escape(ds["name"])}</div>'
        '<div class="page-sub">This workspace runs as an employee agent. Enter the single-use passkey '
        "issued to your account to unlock it. Meanwhile the other workspaces stay available.</div></div>",
        unsafe_allow_html=True,
    )
    with st.form("unlock"):
        key = st.text_input("Passkey", type="password", max_chars=80)
        go = st.form_submit_button("Unlock workspace", type="primary")
    if go:
        if len(key.strip()) < 12:
            st.error("Passkey is at least 12 characters.")
        elif guard(api().post, f"/api/workspaces/{ds['id']}/unlock", {"passkey": key.strip()}) is not None:
            st.rerun()
    _enroll(ds)


def _enroll(ds: dict) -> None:
    """Admin-only: mint an employee passkey (shown once, never stored here)."""
    if (api().user or {}).get("role") != "admin":
        return
    with st.expander("Assign or replace an employee passkey (admin)"):
        with st.form("enroll"):
            code = st.text_input("Employee code for this account", placeholder="EMP-000001", max_chars=10)
            go = st.form_submit_button("Issue passkey")
        if go:
            if not re.fullmatch(r"(?i)EMP-[0-9]{6}", code.strip()):
                st.error("Format: EMP-000001")
            elif res := guard(api().post, f"/api/workspaces/{ds['id']}/employee-passkey",
                              {"employee_code": code.strip()}):
                st.warning("Shown once. Copy it now; it cannot be recovered.")
                st.code(res["passkey"], language=None)


def _locked(ds: dict) -> bool:
    if ds.get("workspace_profile") != "workforce":
        return False
    acc = guard(api().get, f"/api/workspaces/{ds['id']}/access", default={})
    return not (acc or {}).get("unlocked")


def _bar(ds: dict) -> None:
    n = len((schema_of(ds["id"]) or {}).get("tables", []))
    items = [(ds["dialect"], "red"), (ds["kind"], ""), ("read-only guard", "ok")]
    if n:
        items.append((f"{n} tables", ""))
    st.markdown(chips(items), unsafe_allow_html=True)


def _workbench(ds: dict) -> None:
    if goto := st.session_state.pop("wb_goto", None):
        st.session_state["wb_tab"] = goto
    if st.session_state.get("wb_tab") not in TABS:
        st.session_state["wb_tab"] = "Schema"
    tab = st.segmented_control("Workbench", bench.TABS, key="wb_tab", label_visibility="collapsed") or "Schema"
    with st.container(height=HEIGHT + 60, border=True):
        TABS[tab](ds)


def page() -> None:
    top, info = st.columns([2, 3], vertical_alignment="center")
    with top:
        ds = pick_workspace("ws", compact=True)
    if not ds:
        return
    with info:
        _bar(ds)
    if _locked(ds):
        _gate(ds)
        return
    left, right = st.columns([5, 6], gap="medium")
    with left:
        chat.panel(ds, HEIGHT)
    with right:
        _workbench(ds)
