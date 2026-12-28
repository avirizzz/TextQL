"""Chat panel: threads, streamed agent runs, clarify/approve interrupts."""
from html import escape

import streamlit as st

from lib import bench, render
from lib.api import ApiError
from lib.starters import for_profile
from lib.state import api, guard


def _transcript(tid: str) -> list[dict]:
    return st.session_state.setdefault("tx", {}).setdefault(tid, [])


def _load(tid: str) -> None:
    """Fetch server history once per thread; keep any local rich turns."""
    if tid in st.session_state.setdefault("loaded", set()):
        return
    data = guard(api().get, f"/api/threads/{tid}")
    if data is None:
        return
    st.session_state["loaded"].add(tid)
    tx = _transcript(tid)
    if not tx:
        for m in data.get("messages", []):
            if m["role"] == "user":
                tx.append({"role": "user", "text": m["content"]})
            else:
                tx.append({"role": "assistant", "events": [{"event": "answer", "data": {"text": m["content"]}}]})
    st.session_state.setdefault("pending", {})[tid] = data.get("interrupt")


def _run(tid: str, path: str, body: dict) -> None:
    """Stream one run, redrawing the turn as events arrive."""
    events: list[dict] = []
    text, sql = "", ""
    with st.chat_message("assistant"):
        box = st.empty()
        try:
            for ev, data in api().stream(path, body):
                if ev == "token":
                    text += data.get("text", "")
                    with box.container():
                        render.turn(events, text)
                    continue
                if ev == "answer":
                    text = ""
                if ev == "sql":
                    sql = data.get("sql", sql)
                elif ev == "result":
                    bench.set_result(data, sql, "Agent")
                    bench.show("Results")
                elif ev == "chart" and st.session_state.get("wb_result"):
                    st.session_state["wb_result"]["chart"] = data.get("spec") or data
                events.append({"event": ev, "data": data})
                if ev == "interrupt":
                    st.session_state["pending"][tid] = data
                if ev == "done":
                    if data.get("status") != "interrupted":
                        st.session_state["pending"][tid] = None
                    break
                with box.container():
                    render.turn(events, text)
        except ApiError as exc:
            events.append({"event": "error", "data": {"message": exc.text, "code": str(exc.status)}})
        with box.container():
            render.turn(events)
    _transcript(tid).append({"role": "assistant", "events": events})


def _approval(tid: str, it: dict) -> None:
    kind = it.get("kind")
    with st.container(border=True):
        if kind == "clarify":
            st.markdown(f"**The agent needs input:** {it.get('question', '')}")
            for i, opt in enumerate(it.get("options") or []):
                label = opt if isinstance(opt, str) else opt.get("label", str(opt))
                if st.button(label, key=f"opt{i}"):
                    st.session_state["action"] = {"tid": tid, "path": "resume", "body": {"payload": {"answer": label}}}
                    st.rerun()
            ans = st.text_input("Or answer yourself", key="clar")
            if st.button("Send answer") and ans.strip():
                st.session_state["action"] = {"tid": tid, "path": "resume", "body": {"payload": {"answer": ans}}}
                st.rerun()
            return
        write = kind == "approve_write"
        st.markdown("**Approval needed**" + (" · writes data" if write else " · heavy query"))
        if it.get("message") or it.get("reason"):
            st.write(it.get("message") or it.get("reason"))
        if it.get("destructive"):
            st.error("Destructive statement: review carefully.")
        if it.get("plan"):
            st.json(it["plan"], expanded=False)
        if it.get("changes"):
            render.schema_event({"mode": "preview", "changes": it["changes"]})
        sql = st.text_area("SQL", it.get("sql", ""), height=140, key="appsql",
                           disabled=bool(it.get("requires_passkey")))
        passkey = None
        if it.get("requires_passkey"):
            st.caption("This write needs a single-use passkey (issued to you, valid for a short time).")
            if st.button("Issue passkey") and it.get("action_id"):
                got = guard(api().post, f"/api/workspace-actions/{it['action_id']}/passkey")
                if got:
                    st.session_state["pk"] = got["passkey"]
                    st.caption(f"Expires in {got.get('expires_in')} s")
            passkey = st.text_input("Passkey", value=st.session_state.get("pk", ""), key="pkin", type="password")
        c1, c2, _ = st.columns([1, 1, 4])
        if c1.button("Approve", type="primary"):
            payload = {"approved": True}
            if passkey:
                payload["passkey"] = passkey
            elif write and sql.strip() != (it.get("sql") or "").strip():
                payload["sql"] = sql
            st.session_state["action"] = {"tid": tid, "path": "resume", "body": {"payload": payload}}
            st.session_state.pop("pk", None)
            st.rerun()
        if c2.button("Reject"):
            st.session_state["action"] = {"tid": tid, "path": "resume", "body": {"payload": {"approved": False}}}
            st.rerun()


def _empty(tid: str, ds: dict) -> None:
    """Short hero + starter prompts shown before the first message."""
    st.markdown(
        '<span class="kicker">Ask anything</span>'
        f'<div class="hero-title sm">What should we work on in <em>{escape(ds["name"])}</em>?</div>'
        '<div class="page-sub">Ask a question, investigate an issue, or prepare a change for your approval.</div>',
        unsafe_allow_html=True,
    )
    for i, q in enumerate(for_profile(ds.get("workspace_profile"))):
        if st.button(q, key=f"st{i}", width="stretch"):
            st.session_state["action"] = {"tid": tid, "path": "message", "body": {"message": q, "attachments": []}}
            st.rerun()


def _threads(ds: dict) -> str | None:
    """Compact thread picker + new-chat button; returns the active thread id."""
    a = api()
    threads = [t for t in guard(a.get, "/api/threads", default=[]) or [] if t["datasource_id"] == ds["id"]]
    ids = [t["id"] for t in threads]
    tid = st.session_state.get("tid")
    if tid not in ids:
        tid = ids[0] if ids else None
    pick, new = st.columns([6, 1])
    if ids:
        titles = {t["id"]: (t["title"] or "New chat")[:48] for t in threads}
        tid = pick.selectbox("Thread", ids, index=ids.index(tid), format_func=titles.get,
                             label_visibility="collapsed")
    if new.button("＋", help="New chat", width="stretch"):
        if t := guard(a.post, "/api/threads", {"datasource_id": ds["id"]}):
            st.session_state["tid"] = t["id"]
            st.rerun()
    st.session_state["tid"] = tid
    return tid


def _turns(tid: str, ds: dict) -> dict | None:
    """Draw the transcript, run any queued action, return the pending interrupt."""
    _load(tid)
    if not _transcript(tid) and "action" not in st.session_state:
        _empty(tid, ds)
    for m in _transcript(tid):
        with st.chat_message(m["role"]):
            if m["role"] == "user":
                st.markdown(m["text"])
            else:
                render.turn(m["events"])
    if act := st.session_state.pop("action", None):
        if act["tid"] == tid:
            if act["path"] == "message":
                _transcript(tid).append({"role": "user", "text": act["body"]["message"]})
                with st.chat_message("user"):
                    st.markdown(act["body"]["message"])
            _run(tid, f"/api/threads/{tid}/{'messages' if act['path'] == 'message' else 'resume'}", act["body"])
            st.session_state.pop("appsql", None)
            st.rerun()
    it = st.session_state.get("pending", {}).get(tid)
    if it:
        _approval(tid, it)
    return it


def panel(ds: dict, height: int = 560) -> None:
    """Chat column: thread bar, scrolling transcript, input."""
    a = api()
    tid = _threads(ds)
    made = st.session_state.setdefault("autochat", set())
    if not tid:
        if ds["id"] not in made:
            made.add(ds["id"])  # auto-create once per workspace
            if t := guard(a.post, "/api/threads", {"datasource_id": ds["id"]}):
                st.session_state["tid"] = t["id"]
                st.rerun()
        st.info("Press ＋ to start a chat.")
        return
    with st.container(height=height, border=True):
        it = _turns(tid, ds)
        follow = None
        last = next((m for m in reversed(_transcript(tid)) if m["role"] == "assistant"), None)
        if last and not it:
            ans = next((e["data"] for e in last["events"] if e["event"] == "answer"), {})
            for i, f in enumerate((ans.get("followups") or [])[:3]):
                if st.button(f, key=f"fu{i}"):
                    follow = f
    if prompt := (st.chat_input("Ask about this workspace", max_chars=4000, disabled=bool(it)) or follow):
        st.session_state["action"] = {"tid": tid, "path": "message", "body": {"message": prompt, "attachments": []}}
        st.rerun()
