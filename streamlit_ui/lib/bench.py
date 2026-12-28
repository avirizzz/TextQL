"""Shared workbench state: active tab, SQL editor draft, last result."""
import streamlit as st

TABS = ["Schema", "SQL", "Results"]


def show(tab: str) -> None:
    """Request a tab switch; applied before the tab widget renders."""
    st.session_state["wb_goto"] = tab


def set_sql(sql: str) -> None:
    """Load SQL into the editor (call before the editor renders, or from a callback)."""
    st.session_state["sql_draft"] = sql
    st.session_state["sql_w"] = sql


def set_result(result: dict, sql: str = "", source: str = "", chart: dict | None = None) -> None:
    st.session_state["wb_result"] = {"result": result, "sql": sql, "source": source, "chart": chart}
