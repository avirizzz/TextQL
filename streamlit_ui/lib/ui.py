"""Shared look: theme CSS, brand, page headers, chips."""
from html import escape
from pathlib import Path

import streamlit as st

_CSS = Path(__file__).resolve().parent.parent / "assets" / "theme.css"


def theme() -> None:
    st.markdown(f"<style>{_CSS.read_text()}</style>", unsafe_allow_html=True)


def brand() -> None:
    st.markdown('<div class="brand"><div class="brand-mark">T</div>'
                '<div class="brand-name">TEXT<i>QL</i></div></div>', unsafe_allow_html=True)


def header(kicker: str, title: str, sub: str = "") -> None:
    """Kicker badge, big title, muted subtitle (all text escaped)."""
    st.markdown(f'<span class="kicker">{escape(kicker)}</span>'
                f'<div class="page-title">{escape(title)}</div>'
                + (f'<div class="page-sub">{escape(sub)}</div>' if sub else ""), unsafe_allow_html=True)


def chips(items: list[tuple[str, str]]) -> str:
    """HTML for (text, tone) chips; tone is '', red, ok or warn."""
    return "".join(f'<span class="chip {t}">{escape(s)}</span>' for s, t in items)
