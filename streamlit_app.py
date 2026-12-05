"""CampusHelpAI — Notion-inspired dark workspace frontend."""

from __future__ import annotations

import streamlit as st

from frontend.api_client import (
    check_a2a_health,
    check_backend_health,
    get_api_base_url,
    list_enquiries,
)
from frontend.components import esc
from frontend.styles import inject_styles
from frontend.views.history import render_history_view
from frontend.views.knowledge import render_knowledge_view
from frontend.views.staff import TERMINAL_STATUSES, render_staff_view
from frontend.views.student import render_student_view

st.set_page_config(
    page_title="CampusHelpAI",
    page_icon=":material/school:",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_styles()

NAV_ITEMS = [
    ("student", "Student Enquiries", ":material/edit_note:"),
    ("history", "My Enquiries", ":material/history:"),
    ("staff", "Staff Review Desk", ":material/fact_check:"),
    ("knowledge", "Knowledge & Evidence", ":material/menu_book:"),
]

if "active_page" not in st.session_state:
    st.session_state["active_page"] = "student"


def _set_page(page_key: str) -> None:
    st.session_state["active_page"] = page_key


def _status_dot(ok: bool, text: str) -> str:
    dot_cls = "ch-dot-ok" if ok else "ch-dot-err"
    color = "#84C7A2" if ok else "#DC8D8D"
    return (
        f'<span class="ch-status-dot-wrap" style="color:{color};">'
        f'<span class="ch-dot {dot_cls}"></span>{esc(text)}'
        f"</span>"
    )


def _render_sidebar() -> None:
    with st.sidebar:
        st.markdown(
            """
            <div class="ch-brand">
                <div class="ch-brand-icon" aria-hidden="true">
                    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                        <path d="M22 10v6M2 10l10-5 10 5-10 5z"/>
                        <path d="M6 12v5c3 3 9 3 12 0v-5"/>
                    </svg>
                </div>
                <div>
                    <div class="ch-brand-title">CampusHelpAI</div>
                    <div class="ch-brand-sub">Evidence-grounded university helpdesk</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Check live system status & pending count
        backend_health = check_backend_health()
        a2a_health = check_a2a_health()
        pending_count = None
        if backend_health["ok"]:
            records, rec_err = list_enquiries()
            if not rec_err:
                pending_count = sum(
                    1 for r in records if r.get("status") not in TERMINAL_STATUSES
                )

        st.markdown('<div class="ch-sidebar-label">Workspace</div>', unsafe_allow_html=True)
        active = st.session_state["active_page"]
        for key, label, icon in NAV_ITEMS:
            display_label = label
            if key == "staff" and pending_count is not None and pending_count > 0:
                display_label = f"{label} ({pending_count})"
            st.button(
                display_label,
                key=f"nav_{key}",
                icon=icon,
                type="primary" if active == key else "secondary",
                use_container_width=True,
                on_click=_set_page,
                args=(key,),
            )

        st.markdown('<div class="ch-sidebar-label" style="margin-top:0.9rem;">System</div>', unsafe_allow_html=True)
        st.markdown(
            f"""
            <div class="ch-sys-card">
                <div class="ch-sys-row">
                    <span class="ch-sys-name">Backend API</span>
                    {_status_dot(backend_health["ok"], backend_health["status_text"])}
                </div>
                <div class="ch-sys-row">
                    <span class="ch-sys-name">A2A Specialist</span>
                    {_status_dot(a2a_health["ok"], a2a_health["status_text"])}
                </div>
                <div class="ch-sys-meta">
                    <div><strong style="color:#A0A0A0;font-weight:500;">Workspace:</strong> Local Campus Demo</div>
                    <div class="ch-mono" style="font-size:0.71rem;margin-top:2px;">{esc(get_api_base_url())}</div>
                    <div style="margin-top:4px;">Open workspace without role-based login.</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown("<div style='height:0.45rem;'></div>", unsafe_allow_html=True)
        if st.button(
            "Refresh status",
            key="sidebar_refresh_status",
            icon=":material/refresh:",
            use_container_width=True,
        ):
            check_backend_health.clear()
            check_a2a_health.clear()
            st.rerun()


_render_sidebar()

current_page = st.session_state["active_page"]
if current_page == "student":
    render_student_view()
elif current_page == "history":
    render_history_view()
elif current_page == "staff":
    render_staff_view()
elif current_page == "knowledge":
    render_knowledge_view()
else:
    render_student_view()
