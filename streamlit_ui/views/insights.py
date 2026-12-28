"""Insights: runs, metrics, feedback, audit chain, traces, memory and eval report."""
import pandas as pd
import streamlit as st

from lib.state import api, guard
from lib.ui import header


def _runs(a) -> None:
    runs = guard(a.get, "/api/runs", limit=100, default=[]) or []
    if not runs:
        st.caption("No runs yet.")
        return
    df = pd.DataFrame(runs)[["created_at", "question", "status", "intent", "retries", "latency_ms", "cost_usd", "id"]]
    st.dataframe(df, hide_index=True, width="stretch")
    rid = st.selectbox("Give feedback on a run", [r["id"] for r in runs],
                       format_func=lambda i: next(r["question"][:70] for r in runs if r["id"] == i))
    note = st.text_input("Comment (optional; thumbs-down notes become rules)", max_chars=1000)
    c1, c2, _ = st.columns([1, 1, 6])
    for col, rating, icon in ((c1, "up", "👍"), (c2, "down", "👎")):
        if col.button(icon, key=f"fb{rating}"):
            guard(a.post, f"/api/runs/{rid}/feedback", {"rating": rating, "comment": note or None}, default=None)
            st.toast("Feedback saved")


def _metrics(a) -> None:
    hours = st.select_slider("Window (hours)", [1, 6, 24, 72, 168, 720], value=24)
    m = guard(a.get, "/api/metrics/summary", hours=hours)
    if not m:
        return
    scalars = {k: v for k, v in m.items() if not isinstance(v, (list, dict))}
    cols = st.columns(max(1, min(len(scalars), 5)))
    for i, (k, v) in enumerate(scalars.items()):
        cols[i % len(cols)].metric(k.replace("_", " "), f"{v:,.4g}" if isinstance(v, float) else v)
    for k, v in m.items():
        if isinstance(v, (list, dict)) and v:
            st.markdown(f"**{k.replace('_', ' ')}**")
            st.dataframe(pd.DataFrame(v if isinstance(v, list) else [v]), hide_index=True, width="stretch")


def _audit(a) -> None:
    c1, c2 = st.columns([1, 3])
    if c1.button("Verify hash chain"):
        v = guard(a.get, "/api/audit/verify")
        if v:
            (st.success if v["ok"] else st.error)("Chain intact" if v["ok"] else f"Broken at event {v['broken_id']}")
    action = c2.text_input("Filter by action", "", max_chars=64)
    rows = guard(a.get, "/api/audit", limit=200, action=action or None, default=[]) or []
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


def _traces(a) -> None:
    rows = guard(a.get, "/api/traces", limit=50, default=[]) or []
    if not rows:
        st.caption("No traces.")
        return
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    rid = st.selectbox("Open trace", [r["run_id"] for r in rows])
    if rid and st.button("Load trace"):
        st.json(guard(a.get, f"/api/traces/{rid}") or {}, expanded=1)


def _memory(a) -> None:
    facts = guard(a.get, "/api/me/memory", default=[]) or []
    if facts:
        st.dataframe(pd.DataFrame(facts), hide_index=True, width="stretch")
    else:
        st.caption("Nothing remembered.")
    ev = guard(a.get, "/api/evals/latest")
    if ev:
        st.markdown("**Latest eval report**")
        st.json(ev, expanded=1)


def page() -> None:
    header(
        'Insights // Observability',
        'Insights',
        'Runs, metrics, memory, evals, audit log and traces.',
    )
    a = api()
    names = ["Runs", "Metrics", "Memory & evals"] + (["Audit", "Traces"] if a.can("audit") else [])
    tabs = st.tabs(names)
    for tab, name in zip(tabs, names, strict=True):
        with tab:
            {"Runs": _runs, "Metrics": _metrics, "Memory & evals": _memory, "Audit": _audit, "Traces": _traces}[name](a)
