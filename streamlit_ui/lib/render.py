"""Render agent SSE events (one assistant turn) with Streamlit widgets."""
import pandas as pd
import streamlit as st

LABELS = {"completed": "done", "interrupted": "waiting for you", "failed": "failed", "cancelled": "cancelled"}


def _calls(v) -> int:
    """Backend sends a count or a per-call list; show the count."""
    return len(v) if isinstance(v, (list, tuple)) else int(v or 0)


def frame(result: dict) -> pd.DataFrame:
    return pd.DataFrame(result.get("rows") or [], columns=result.get("columns") or None)


def chart(spec: dict, result: dict | None) -> None:
    if not result or not result.get("rows"):
        return
    df = frame(result)
    x, ys = spec.get("x"), spec.get("y")
    ys = [ys] if isinstance(ys, str) else list(ys or [])
    ys = [c for c in ys if c in df.columns]
    kind = spec.get("type", "bar")
    if spec.get("title"):
        st.caption(spec["title"])
    if x not in df.columns or not ys:
        num = df.select_dtypes("number")
        if len(df.columns) >= 2 and not num.empty:
            st.bar_chart(df.set_index(df.columns[0])[[c for c in num.columns if c != df.columns[0]]])
        return
    if kind == "scatter":
        st.scatter_chart(df, x=x, y=ys)
    else:
        fn = {"line": st.line_chart, "area": st.area_chart}.get(kind, st.bar_chart)
        fn(df.set_index(x)[ys])


def steps(events: list[dict]) -> None:
    nodes = [e["data"] for e in events if e["event"] == "node"]
    plan = next((e["data"] for e in events if e["event"] == "plan"), None)
    tables = next((e["data"] for e in events if e["event"] == "tables"), None)
    if not (nodes or plan or tables):
        return
    with st.expander("Agent steps", expanded=False):
        if plan:
            st.markdown(f"**Plan** ({plan.get('intent', '')})")
            for s in plan.get("steps") or []:
                st.markdown(f"- {s if isinstance(s, str) else s.get('title') or s}")
        if tables:
            st.markdown("**Tables considered:** " + ", ".join(f"`{t}`" for t in tables.get("tables", [])))
        done = {}
        for n in nodes:
            done[n.get("node")] = n  # last status per node
        for n in done.values():
            ms = f" · {n['ms']} ms" if n.get("ms") is not None else ""
            st.markdown(f"- `{n.get('node')}` {n.get('status', '')} {n.get('label') or ''}{ms}")


def schema_event(d: dict) -> None:
    changes = d.get("changes") or []
    if d.get("mode") in ("preview", "applied") and changes:
        st.markdown("**Schema changes** (" + d["mode"] + ")")
        st.dataframe(pd.DataFrame(changes), hide_index=True, width="stretch")


def turn(events: list[dict], live_text: str = "") -> None:
    """Draw a whole assistant turn from its collected events."""
    steps(events)
    result = None
    for e in events:
        ev, d = e["event"], e["data"]
        if ev == "sql" and d.get("sql"):
            with st.expander(f"SQL (attempt {d.get('attempt', 1)} · {d.get('dialect', '')})", expanded=True):
                st.code(d["sql"], language="sql")
                if d.get("explanation"):
                    st.caption(d["explanation"])
                if d.get("assumptions"):
                    st.caption("Assumptions: " + "; ".join(map(str, d["assumptions"])))
        elif ev == "validation" and d.get("ok") is False:
            st.warning("Validation: " + "; ".join(map(str, d.get("errors") or ["rejected"])))
        elif ev == "result":
            result = d
            n = d.get("row_count", len(d.get("rows") or []))
            st.caption(f"{n} rows · {d.get('elapsed_ms', 0)} ms" + (" · truncated" if d.get("truncated") else ""))
            st.dataframe(frame(d), hide_index=True, width="stretch")
        elif ev == "chart":
            chart(d.get("spec") or d, result)
        elif ev == "schema":
            schema_event(d)
        elif ev == "shell":
            st.code(f"$ {d.get('command', '')}\n{d.get('output', '')}", language="bash")
        elif ev == "error":
            st.error(d.get("message", "error") + (f" ({d['code']})" if d.get("code") else ""))
            for s in d.get("suggestions") or []:
                st.caption(f"Try: {s}")
        elif ev == "answer":
            st.markdown(d.get("text", ""))
            meta = []
            if d.get("confidence") is not None:
                meta.append(f"confidence {d['confidence']}")
            meta += [f"⚠ {c}" for c in d.get("caveats") or []]
            if meta:
                st.caption(" · ".join(map(str, meta)))
            for s in d.get("sources") or []:
                st.caption(f"Source · {s.get('kind', '')}: {s.get('label', '')} {s.get('detail') or ''}")
        elif ev == "usage":
            st.caption(f"{d.get('tokens_in', 0)} in / {d.get('tokens_out', 0)} out tokens · "
                       f"${d.get('cost_usd', 0):.4f} · {d.get('latency_ms', 0)} ms · "
                       f"{_calls(d.get('model_calls'))} calls")
    if live_text:
        st.markdown(live_text + "▌")
