"""CampusHelpAI — Notion-inspired dark workspace frontend."""

from __future__ import annotations

import streamlit as st

from frontend.api_client import (
    check_backend_health,
    check_backend_readiness,
    get_api_base_url,
    get_review_queue,
    logout_session,
)
from frontend.components import badge_html, esc
from frontend.styles import inject_styles
from frontend.views.auth import render_auth_view
from frontend.views.history import render_history_view
from frontend.views.knowledge import render_knowledge_view
from frontend.views.staff import render_staff_view
from frontend.views.student import render_student_view

st.set_page_config(
    page_title="CampusHelpAI",
    page_icon=":material/school:",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_styles()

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


def _sign_out() -> None:
    access = st.session_state.pop("auth_access_token", None)
    refresh = st.session_state.pop("auth_refresh_token", None)
    if access and refresh:
        logout_session(access_token=access, refresh_token=refresh)
    for k in (
        "auth_user",
        "last_enquiry",
        "history_selected_record",
        "staff_selected_id",
        "staff_confirm_action",
        "staff_decided_ids",
        "staff_last_verify_result",
    ):
        st.session_state.pop(k, None)
    st.session_state["active_page"] = "student"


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

        backend_health = check_backend_health()
        readiness = check_backend_readiness() if backend_health["ok"] else {"db_ok": False, "ollama_ok": False}

        user = st.session_state.get("auth_user")
        is_authenticated = bool(st.session_state.get("auth_access_token") and user)

        if is_authenticated:
            role = user.get("role", "student")
            pending_count = None
            if backend_health["ok"] and role in {"staff", "admin"}:
                q_data, q_err = get_review_queue()
                if q_data and not q_err:
                    pending_count = q_data.get("pending_count", 0)

            st.markdown('<div class="ch-sidebar-label">Workspace</div>', unsafe_allow_html=True)
            nav_items = [
                ("student", "Student Enquiries", ":material/edit_note:"),
                ("history", "My Enquiries", ":material/history:"),
            ]
            if role in {"staff", "admin"}:
                nav_items.append(("staff", "Staff Review Desk", ":material/fact_check:"))
            nav_items.append(("knowledge", "Knowledge & Evidence", ":material/menu_book:"))

            active = st.session_state["active_page"]
            for key, label, icon in nav_items:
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

            st.markdown('<div class="ch-sidebar-label" style="margin-top:0.85rem;">Account</div>', unsafe_allow_html=True)
            role_badge = badge_html(role.upper(), "blue" if role == "student" else "amber")
            st.markdown(
                f"""
                <div class="ch-sys-card" style="margin-bottom:0.45rem;">
                    <div style="display:flex;justify-content:space-between;align-items:center;gap:0.4rem;">
                        <strong style="font-size:0.83rem;color:#E6E6E6;">{esc(user.get("full_name", ""))}</strong>
                        {role_badge}
                    </div>
                    <div style="font-size:0.74rem;color:#A0A0A0;margin-top:0.25rem;word-break:break-all;">{esc(user.get("email", ""))}</div>
                    <div class="ch-mono" style="font-size:0.71rem;color:#777777;margin-top:0.2rem;">org: {esc(user.get("organization_slug", ""))}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.button(
                "Sign out",
                key="sidebar_sign_out",
                icon=":material/logout:",
                use_container_width=True,
                on_click=_sign_out,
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
                    <span class="ch-sys-name">PostgreSQL</span>
                    {_status_dot(readiness["db_ok"], "Connected" if readiness["db_ok"] else "Unavailable")}
                </div>
                <div class="ch-sys-row">
                    <span class="ch-sys-name">Ollama LLM</span>
                    {_status_dot(readiness["ollama_ok"], "Ready" if readiness["ollama_ok"] else "Offline")}
                </div>
                <div class="ch-sys-meta">
                    <div class="ch-mono" style="font-size:0.71rem;">{esc(get_api_base_url())}</div>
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
            check_backend_readiness.clear()
            st.rerun()


_render_sidebar()

if not (st.session_state.get("auth_access_token") and st.session_state.get("auth_user")):
    render_auth_view()
else:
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
