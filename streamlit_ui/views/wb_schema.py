"""Workbench tab: ER diagram, table inspector, sample rows."""
import pandas as pd
import streamlit as st

from lib import bench
from lib.er import build
from lib.flow import LAYOUTS, diagram
from lib.render import frame
from lib.state import _schema, api, guard, schema_of
from lib.ui import chips

MODES = {"All columns": "all", "Keys only": "keys", "Compact": "none"}


def _inspector(ds: dict, tables: list[dict], pick: str | None) -> None:
    names = [t["name"] for t in tables]
    t = next(x for x in tables if x["name"] == (st.selectbox(
        "Inspect table", names, index=names.index(pick) if pick in names else 0)))
    n = t.get("row_count")
    st.caption((t.get("description") or "") + (f"  ·  {n:,} rows" if n is not None else ""))
    cols = pd.DataFrame(t["columns"])
    keep = [c for c in ("name", "type", "primary_key", "nullable", "pii") if c in cols]
    st.dataframe(cols[keep], hide_index=True, width="stretch", height=min(35 * len(cols) + 40, 300))
    for fk in t.get("foreign_keys", []):
        st.markdown(f"`{fk['column']}` → `{fk['ref_table']}.{fk['ref_column']}`")
    c1, c2 = st.columns(2)
    if c1.button("Sample rows", key="smp", width="stretch"):
        res = guard(api().get, f"/api/datasources/{ds['id']}/tables/{t['name']}/sample")
        if res:
            st.dataframe(frame(res), hide_index=True, width="stretch")
    if c2.button("Query this table", key="qry", width="stretch"):
        bench.set_sql(f"SELECT * FROM {t['name']} LIMIT 50")
        bench.show("SQL")
        st.rerun()


def tab(ds: dict) -> None:
    sch = schema_of(ds["id"])
    if not sch:
        return
    tables = sch.get("tables", [])
    if not tables:
        st.info("This workspace has no tables yet. Ask the agent to design a schema in the chat.")
        return
    rels = sum(len(t.get("foreign_keys", [])) for t in tables)
    c1, c2, c3, c4 = st.columns([3, 3, 2, 1])
    names = [t["name"] for t in tables]
    focus = c1.selectbox("Focus", ["All tables", *names], label_visibility="collapsed")
    mode = c2.segmented_control("Columns", list(MODES), default="All columns", label_visibility="collapsed")
    layout = c3.selectbox("Layout", [*LAYOUTS, "Static image"], label_visibility="collapsed")
    if c4.button("⟳", help="Reload schema", width="stretch"):
        _schema.clear()
        st.session_state.pop("er_sig", None)
        st.rerun()
    badges = [(f"{len(tables)} tables", "red"), (f"{rels} relations", ""), ("🔑 PK", "red"), ("🔗 FK", "warn")]
    st.markdown(chips(badges)
                + '<span class="hint"> drag nodes · scroll to zoom · click a table to inspect</span>',
                unsafe_allow_html=True)
    pick = None if focus == "All tables" else focus
    cols = MODES.get(mode or "All columns", "all")
    if layout == "Static image":
        st.graphviz_chart(build(tables, cols, pick), width="stretch")
        clicked = None
    else:
        clicked = diagram(ds["id"], tables, cols, pick, layout)
    with st.container(border=True):
        _inspector(ds, tables, clicked or pick)
