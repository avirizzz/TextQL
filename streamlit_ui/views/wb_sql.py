"""Workbench tab: SQL editor with validate, plan, run, AI explain/fix and transpile."""
import streamlit as st

from lib import bench
from lib.api import ApiError
from lib.state import api, guard

DIALECTS = ["sqlite", "postgres", "mysql"]


def _validation(v: dict) -> None:
    label = ("Valid" if v.get("ok") else "Rejected") + f" · {v.get('statement_kind')}"
    (st.success if v.get("ok") else st.error)(label)
    for m in (v.get("errors") or []):
        st.error(m)
    for m in (v.get("warnings") or []):
        st.warning(m)
    if v.get("destructive"):
        st.error("Destructive statement")
    if v.get("tables"):
        st.caption("Tables: " + ", ".join(v["tables"]))


def _run(body: dict) -> None:
    try:
        out = api().post("/api/sql/run", body)
    except ApiError as exc:
        if exc.status == 409 and isinstance(exc.detail, dict) and exc.detail.get("needs_approval"):
            st.session_state["sqlw"] = exc.detail
        else:
            st.error(f"{exc.status}: {exc.text}")
        return
    st.session_state.pop("sqlw", None)
    if "result" in out:
        bench.set_result(out["result"], body["sql"], "SQL editor")
        bench.show("Results")
        st.rerun()
    st.success(f"Write applied: {out['write']['rows_affected']} rows affected")


def _transpile(a, sql: str, dialect: str) -> None:
    with st.expander("Dialect transpile"):
        c1, c2, c3 = st.columns(3)
        src = c1.selectbox("From", DIALECTS, index=DIALECTS.index(dialect) if dialect in DIALECTS else 0)
        dst = c2.selectbox("To", DIALECTS, index=1)
        test = c3.checkbox("Test on target")
        if st.button("Transpile", disabled=not sql.strip()) and (
                t := guard(a.post, "/api/sql/transpile", {"sql": sql, "source": src, "target": dst, "test": test})):
            if t["ok"]:
                st.code(t["sql"], language="sql")
            for m in t.get("errors", []) + t.get("warnings", []):
                st.warning(m)
            if t.get("target_message"):
                st.caption(t["target_message"])


def tab(ds: dict) -> None:
    a = api()
    st.session_state.setdefault("sql_w", st.session_state.get("sql_draft", ""))
    sql = st.text_area("SQL", key="sql_w", height=170, placeholder="SELECT * FROM ...", label_visibility="collapsed")
    st.session_state["sql_draft"] = sql
    base = {"datasource_id": ds["id"], "sql": sql}
    ready = bool(sql.strip())
    c = st.columns(5)
    if c[0].button("Run", type="primary", disabled=not ready, width="stretch"):
        st.session_state.pop("sqlw", None)
        _run(base)
    if c[1].button("Validate", disabled=not ready, width="stretch") and (v := guard(a.post, "/api/sql/validate", base)):
        _validation(v)
    if c[2].button("Plan", disabled=not ready, width="stretch") and (p := guard(a.post, "/api/sql/plan", base)):
        st.code("\n".join(p.get("steps", [])))
        st.caption(f"~{p.get('est_rows_scanned', 0):,} rows scanned · full scans: {p.get('full_scans') or 'none'}")
    if c[3].button("Explain", disabled=not ready, width="stretch", help="AI") and (
            x := guard(a.post, "/api/sql/explain", base)):
        st.write(x.get("explanation") or x)
    if c[4].button("Fix", disabled=not ready, width="stretch", help="AI") and (
            x := guard(a.post, "/api/sql/fix", base)):
        st.code(x.get("sql", ""), language="sql")
        st.caption(x.get("explanation", ""))
        st.button("Use fixed SQL", on_click=bench.set_sql, args=(x.get("sql", ""),))
    if w := st.session_state.get("sqlw"):
        with st.container(border=True):
            st.warning("This statement writes data. Review it, then approve.")
            st.code("\n".join(w.get("statements", [])), language="sql")
            if st.button("Approve write", type="primary"):
                _run({**base, "approval_token": w["approval_token"]})
    _transpile(a, sql, ds.get("dialect", "sqlite"))
