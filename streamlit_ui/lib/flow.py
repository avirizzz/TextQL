"""Interactive ER diagram (React Flow via streamlit-flow-component)."""
import streamlit as st
from streamlit_flow import streamlit_flow
from streamlit_flow.elements import StreamlitFlowEdge, StreamlitFlowNode
from streamlit_flow.layouts import ForceLayout, LayeredLayout, RadialLayout, TreeLayout
from streamlit_flow.state import StreamlitFlowState

from lib.er import MAX_COLS, neighbours

BG, HEAD, LINE, DIM = "#0c0c0e", "#26262c", "#3a3a42", "#90909a"
RED, FG = "#ef233c", "#f4f4f5"
WIDTH = 250

LAYOUTS = {
    "Layered →": lambda: LayeredLayout("right", 70, 140),
    "Layered ↓": lambda: LayeredLayout("down", 60, 90),
    "Tree": lambda: TreeLayout("right", 70),
    "Radial": lambda: RadialLayout(90),
    "Force": lambda: ForceLayout(110),
}


def _rows(t: dict, mode: str) -> list[str]:
    """Markdown lines for the visible columns (hard line breaks)."""
    fks = {fk["column"] for fk in t.get("foreign_keys", [])}
    cols = t["columns"]
    if mode == "none":
        n = t.get("row_count")
        return [f"{len(cols)} cols" + (f" · {n:,} rows" if n is not None else "")]
    if mode == "keys":
        cols = [c for c in cols if c.get("primary_key") or c["name"] in fks]
    out = []
    for c in cols[:MAX_COLS]:
        icon = "🔑" if c.get("primary_key") else "🔗" if c["name"] in fks else "▫️"
        pii = " 🛡️" if c.get("pii") else ""
        out.append(f"{icon} `{c['name']}` *{str(c.get('type', ''))[:16].lower()}*{pii}")
    if len(cols) > MAX_COLS:
        out.append(f"*+{len(cols) - MAX_COLS} more*")
    return out


def _node(t: dict, mode: str, hot: bool) -> StreamlitFlowNode:
    body = "  \n".join([f"**{t['name']}**", *_rows(t, mode)])
    style = {
        "width": WIDTH, "background": BG, "color": FG, "textAlign": "left", "fontSize": 12,
        "padding": "10px 12px", "borderRadius": 4, "lineHeight": 1.5,
        "border": f"1px solid {RED if hot else LINE}",
        "boxShadow": f"0 0 0 1px {RED}, 0 0 18px rgb(239 35 60 / 35%)" if hot else "none",
    }
    return StreamlitFlowNode(
        t["name"], (0, 0), {"content": body}, node_type="default", selectable=True,
        source_position="right", target_position="left", style=style,
    )


def _edges(sel: list[dict], names: set[str], focus: str | None) -> list[StreamlitFlowEdge]:
    out = []
    for t in sel:
        for i, fk in enumerate(t.get("foreign_keys", [])):
            if fk["ref_table"] not in names:
                continue
            hot = focus in (t["name"], fk["ref_table"])
            color = RED if hot else "#6b6b75"
            out.append(StreamlitFlowEdge(
                f"{t['name']}.{fk['column']}#{i}", t["name"], fk["ref_table"], edge_type="smoothstep",
                marker_end={"type": "arrowclosed", "color": color, "width": 16, "height": 16},
                animated=hot, label=fk["column"], label_style={"fill": DIM, "fontSize": 10},
                label_bg_style={"fill": BG}, label_show_bg=True,
                style={"stroke": color, "strokeWidth": 2 if hot else 1.3},
            ))
    return out


def diagram(ds_id: str, tables: list[dict], mode: str, focus: str | None, layout: str, height: int = 520) -> str | None:
    """Render the diagram; return the id of a clicked table (or None)."""
    keep = neighbours(tables, focus) if focus else {t["name"] for t in tables}
    sel = [t for t in tables if t["name"] in keep]
    sig = (ds_id, mode, focus, layout, tuple(sorted(keep)), sum(len(t["columns"]) for t in sel))
    if st.session_state.get("er_sig") != sig:  # rebuild (and re-layout) only when inputs change
        nodes = [_node(t, mode, focus == t["name"]) for t in sel]
        st.session_state["er_sig"] = sig
        st.session_state["er_state"] = StreamlitFlowState(nodes, _edges(sel, keep, focus))
    state = streamlit_flow(
        f"er-{abs(hash(sig))}", st.session_state["er_state"], height=height, fit_view=True,
        layout=LAYOUTS[layout](), get_node_on_click=True, show_minimap=True, show_controls=True,
        hide_watermark=True, min_zoom=0.15, pan_on_drag=True, allow_zoom=True,
        style={"background": "transparent"},
    )
    st.session_state["er_state"] = state
    return getattr(state, "selected_id", None)
