"""Workbench tab: latest result (from chat or the SQL editor), chart and CSV."""
import streamlit as st

from lib import bench, render


def tab(ds: dict) -> None:
    hit = st.session_state.get("wb_result")
    if not hit:
        st.info("No results yet. Run a query in the SQL tab, or ask the agent in the chat.")
        return
    r = hit["result"]
    n = r.get("row_count", len(r.get("rows") or []))
    st.caption(f"{hit['source'] or 'query'} · {n} rows · {r.get('elapsed_ms', 0)} ms"
               + (" · truncated" if r.get("truncated") else ""))
    if hit["sql"]:
        st.code(hit["sql"], language="sql")
    df = render.frame(r)
    st.dataframe(df, hide_index=True, width="stretch", height=360)
    c1, c2, _ = st.columns([1, 1, 2])
    c1.download_button("Download CSV", df.to_csv(index=False), "result.csv", "text/csv", width="stretch")
    if hit["sql"] and c2.button("Edit in SQL", width="stretch"):
        bench.set_sql(hit["sql"])
        bench.show("SQL")
        st.rerun()
    if hit.get("chart") or len(df.columns) >= 2:
        with st.expander("Chart", expanded=bool(hit.get("chart"))):
            render.chart(hit.get("chart") or {}, r)
