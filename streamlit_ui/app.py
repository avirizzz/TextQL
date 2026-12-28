"""TextQL Streamlit UI: standalone HTTP client of the TextQL backend."""
from html import escape

import streamlit as st

st.set_page_config(page_title="TextQL", page_icon="⌗", layout="wide")

from lib.api import BASE_URL, Api, ApiError  # noqa: E402
from lib.ui import brand, chips, theme  # noqa: E402
from views import insights, mcp, overview, workspace, workspaces  # noqa: E402

PAGES = [
    ("Overview", "overview", "🏠", overview.page),
    ("Workspace", "workspace", "💬", workspace.page),
    ("Projects", "workspaces", "🗄️", workspaces.page),
    ("Insights", "insights", "📊", insights.page),
    ("MCP", "mcp", "🔌", mcp.page),
]


def login_form() -> None:
    left, mid = st.columns([1.15, 1], gap="large")
    with left:
        st.markdown(
            '<span class="kicker">TextQL // Ask anything</span>'
            '<div class="hero-title">Ask your data.<br><em>Approve</em> every change.</div>'
            '<div class="page-sub">An agentic text-to-SQL workspace: read-only by default, '
            'deterministic SQL guard, human-approved writes, full audit trail.</div>'
            + chips([("read-only guard", "red"), ("approval-gated writes", ""), ("audit log", ""),
                     ("MCP", ""), ("MySQL · Postgres · SQLite", "")]),
            unsafe_allow_html=True,
        )
    with mid:
        st.markdown('<div class="brand"><div class="brand-mark">T</div>'
                    '<div class="brand-name">SIGN <i>IN</i></div></div>', unsafe_allow_html=True)
        with st.form("login"):
            user = st.text_input("Username", autocomplete="username")
            pw = st.text_input("Password", type="password", autocomplete="current-password")
            go = st.form_submit_button("Sign in", type="primary", width="stretch")
        st.caption(f"Backend: `{BASE_URL}`")
    if not go:
        return
    client = Api()
    try:
        client.login(user.strip(), pw)
    except ApiError as exc:
        if exc.status == 0:
            mid.error(f"Backend unreachable at {BASE_URL}. Start it, then retry.")
        elif exc.status == 429:
            mid.error("Too many attempts. Wait a minute and retry.")
        elif exc.status == 401:
            mid.error("Invalid username or password.")
        else:
            mid.error(f"Login failed ({exc.status}): {exc.text}")
        return
    st.session_state["api"] = client
    st.rerun()


def shell(client: Api) -> None:
    pages = {p: st.Page(fn, title=t, icon=i, url_path=p, default=(p == "overview")) for t, p, i, fn in PAGES}
    st.session_state["pages"] = pages
    nav = st.navigation(list(pages.values()))
    u = client.user or {}
    with st.sidebar:
        brand()
        perms = chips([(p, "red" if p in ("write", "users") else "") for p in client.permissions])
        st.markdown(
            f'<div class="userbox"><b>{escape(str(u.get("username", "?")))}</b> '
            f'{chips([(str(u.get("role", "user")), "ok")])}<small>{perms}</small></div>',
            unsafe_allow_html=True,
        )
        if st.button("Sign out", width="stretch"):
            client.logout()
            st.session_state.clear()
            st.cache_data.clear()
            st.rerun()
        st.divider()
    nav.run()


theme()
client = st.session_state.get("api")
if client is None:
    login_form()
else:
    shell(client)
