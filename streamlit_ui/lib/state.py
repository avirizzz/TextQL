"""Session helpers: API client, workspace list and error display."""
import streamlit as st

from lib.api import Api, ApiError


def api() -> Api:
    return st.session_state["api"]


def guard(fn, *args, default=None, **kw):
    """Call an API function; show errors in the UI instead of crashing the page."""
    try:
        return fn(*args, **kw)
    except ApiError as exc:
        if exc.status == 401:
            st.session_state.pop("api", None)
            st.rerun()
        st.error(f"{exc.status or 'network'}: {exc.text}")
        return default


@st.cache_data(ttl=20, show_spinner=False)
def _workspaces(_api: Api, user_id: int | str) -> list[dict]:
    return _api.get("/api/datasources")


def workspaces() -> list[dict]:
    a = api()
    return guard(_workspaces, a, (a.user or {}).get("id", 0), default=[]) or []


@st.cache_data(ttl=30, show_spinner=False)
def _schema(_api: Api, user_id: int | str, ds_id: str) -> dict:
    return _api.get(f"/api/datasources/{ds_id}/schema")


def schema_of(ds_id: str) -> dict | None:
    a = api()
    return guard(_schema, a, (a.user or {}).get("id", 0), ds_id)


def pick_workspace(key: str = "ds", label: str = "Workspace", compact: bool = False) -> dict | None:
    """Sidebar-independent selectbox bound to the shared current workspace."""
    items = workspaces()
    if not items:
        st.info("No workspaces visible to this account.")
        return None
    ids = [d["id"] for d in items]
    if goto := st.session_state.pop("ds_goto", None):  # set by Overview "Open workspace"
        st.session_state["ds_id"] = goto
        st.session_state.pop(key, None)
    cur = st.session_state.get("ds_id")
    # default to a workspace that needs no passkey, if any
    free = [i for i, d in enumerate(items) if d.get("workspace_profile") != "workforce"]
    idx = ids.index(cur) if cur in ids else (free[0] if free else 0)
    chosen = st.selectbox(label, items, index=idx, key=key,
                          label_visibility="collapsed" if compact else "visible",
                          format_func=lambda d: f"{d['name']} · {d['kind']} · {d['dialect']}")
    st.session_state["ds_id"] = chosen["id"]
    return chosen
