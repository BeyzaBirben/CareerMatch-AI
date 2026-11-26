from collections.abc import Iterable
from html import escape

import streamlit as st


def summary(values: Iterable[tuple[str, int]]) -> None:
    entries = "".join(
        f"<div><dt>{escape(label)}</dt><dd>{value}</dd></div>" for label, value in values
    )
    st.html(f'<dl class="cm-summary">{entries}</dl>')


def bars(values: Iterable[tuple[str, float | None, str]], maximum: float = 1) -> None:
    rows = []
    for label, value, display in values:
        meter = (
            f'<meter aria-hidden="true" min="0" max="{maximum}" value="{value}"></meter>'
            if value is not None
            else ""
        )
        rows.append(
            f"<div><span>{escape(label)}</span><strong>{escape(display)}</strong>{meter}</div>"
        )
    st.html('<div class="cm-bars">' + "".join(rows) + "</div>")
