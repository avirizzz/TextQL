"""Workspaces: create project workspaces, snapshots/restore, file uploads and table import."""
import streamlit as st

from lib.state import _workspaces, api, guard
from lib.ui import header


def _create(a) -> None:
    with st.form("newws", clear_on_submit=True):
        name = st.text_input("New project workspace name", max_chars=60)
        if st.form_submit_button("Create") and name.strip():
            if info := guard(a.post, "/api/workspaces", {"name": name.strip()}):
                _workspaces.clear()
                st.session_state["ds_id"] = info["id"]
                st.success(f"Created {info['name']}. Ask the agent in Chat to design its schema.")


def _snapshots(a, sb: dict) -> None:
    n = sb.get("tables")
    n = len(n) if isinstance(n, (list, tuple)) else int(n or 0)  # API sends a count
    st.caption(f"{(sb.get('size_bytes') or 0) / 1024:.0f} KB · {n} tables")
    snaps = sb.get("snapshots") or []
    c1, c2 = st.columns([3, 1])
    label = c1.text_input("Snapshot label", key=f"sl{sb['id']}", max_chars=60, label_visibility="collapsed",
                          placeholder="label")
    if c2.button("Snapshot", key=f"sn{sb['id']}") and guard(a.post, f"/api/sandboxes/{sb['id']}/snapshots",
                                                           {"label": label}):
        st.rerun()
    if snaps:
        pick = st.selectbox("Restore point", snaps, key=f"rp{sb['id']}",
                            format_func=lambda s: f"{s['label'] or s['id']} · {s['created_at'][:19]}")
        if st.button("Restore (replaces current data)", key=f"rs{sb['id']}"):
            path = f"/api/sandboxes/{sb['id']}/restore"
            if guard(a.post, path, {"snapshot_id": pick["id"]}, default=False) is None:  # 204 on success
                st.success("Restored")


def _uploads(a, boxes: list[dict]) -> None:
    st.markdown("##### Upload a file")
    f = st.file_uploader("CSV, document or image", key="up")
    if f and st.button("Upload"):
        if ref := guard(a.upload, f.name, f.getvalue(), f.type or "application/octet-stream"):
            st.session_state["last_upload"] = ref
            st.success(f"Uploaded {ref['name']} ({ref['kind']}), id {ref['id']}")
    ref = st.session_state.get("last_upload")
    if ref and ref["kind"] == "csv" and boxes:
        st.markdown("Import last upload as a table")
        sb = st.selectbox("Into workspace", boxes, format_func=lambda s: s["name"], key="impsb")
        table = st.text_input("Table name", "imported_data", max_chars=40)
        if st.button("Import table") and guard(a.post, f"/api/uploads/{ref['id']}/import",
                                               {"sandbox_id": sb["id"], "table": table}) is not None:
            st.success("Imported")


def page() -> None:
    header(
        'Workspaces // Projects',
        'Project workspaces',
        'Build databases from requirements, snapshot, restore and import data.',
    )
    a = api()
    boxes = guard(a.get, "/api/sandboxes", default=[]) or []
    if a.can("sandbox"):
        _create(a)
    st.markdown("##### Your project workspaces")
    if not boxes:
        st.caption("None yet.")
    for sb in boxes:
        with st.expander(sb["name"]):
            _snapshots(a, sb)
    if a.can("upload"):
        st.divider()
        _uploads(a, boxes)
