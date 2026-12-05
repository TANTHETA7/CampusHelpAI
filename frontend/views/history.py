"""My Enquiries workspace view backed by GET /api/v1/enquiries and GET /api/v1/enquiries/{id}."""

from __future__ import annotations

import streamlit as st

from frontend.api_client import get_enquiry, list_enquiries
from frontend.components import (
    badge_html,
    esc,
    format_timestamp,
    render_empty_state,
    render_enquiry_result,
    render_page_header,
    status_badge_meta,
)


def render_history_view() -> None:
    """Render the tenant- and user-scoped enquiry archive view."""
    user = st.session_state.get("auth_user") or {}
    scope_note = (
        "Showing enquiries submitted by your account."
        if user.get("role") == "student"
        else f"Showing organization enquiries for {user.get('organization_slug', 'your organization')}."
    )

    render_page_header(
        kicker="Enquiry Archive",
        title="My Enquiries",
        description=f"{scope_note} Inspect full citations, retrieved policy chunks, agent execution steps, and staff authorization decisions.",
    )

    top_left, top_right = st.columns([4, 1])
    with top_left:
        lookup_id = st.text_input(
            "Inspect by Enquiry ID",
            value=st.session_state.get("history_lookup_id", ""),
            placeholder="Paste full enquiry UUID",
            key="history_lookup_input",
        )
    with top_right:
        st.markdown("<div style='height:1.7rem;'></div>", unsafe_allow_html=True)
        lookup_clicked = st.button("Fetch enquiry", key="history_fetch_btn", use_container_width=True)

    if lookup_clicked:
        if not lookup_id.strip():
            st.warning("Enter an Enquiry ID to look up.")
        else:
            with st.spinner("Fetching enquiry record..."):
                rec, err = get_enquiry(lookup_id.strip())
            if err:
                st.error(err)
            elif rec:
                st.session_state["history_selected_record"] = rec

    st.divider()

    ctrl1, ctrl2, ctrl3 = st.columns([2.5, 1.5, 1])
    with ctrl1:
        search_q = st.text_input(
            "Search questions",
            placeholder="Filter by keyword...",
            key="history_search_q",
        )
    with ctrl2:
        status_filter = st.selectbox(
            "Status",
            options=["All statuses", "pending_human_review", "eligible_for_auto_release", "approved", "rejected"],
            key="history_status_filter",
        )
    with ctrl3:
        st.markdown("<div style='height:1.7rem;'></div>", unsafe_allow_html=True)
        if st.button("Refresh", key="history_refresh_btn", use_container_width=True):
            st.rerun()

    status_arg = None if status_filter == "All statuses" else status_filter
    records, err = list_enquiries(status_filter=status_arg, search=search_q.strip() or None)
    if err:
        st.error(f"Could not load enquiries: {err}")
        return

    if not records:
        render_empty_state(
            "No enquiries found",
            "Submit an enquiry in Student Enquiries or adjust your status/search filter.",
        )
    else:
        st.caption(f"Showing {len(records)} enquiry record(s)")
        for rec in records:
            eid = str(rec.get("id", ""))
            question = rec.get("question", "Untitled enquiry")
            status = rec.get("status", "unknown")
            requires_human = bool(rec.get("requires_human_review", True))
            created_at = format_timestamp(rec.get("created_at"))
            email_addr = rec.get("student_email") or "—"
            label, variant = status_badge_meta(status, requires_human)

            row_col, btn_col = st.columns([5, 1])
            with row_col:
                st.markdown(
                    f"""
                    <div class="ch-card" style="padding:0.8rem 1rem;margin-bottom:0.45rem;">
                        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.75rem;flex-wrap:wrap;">
                            <div style="font-size:0.9rem;font-weight:500;color:#E6E6E6;flex:1;min-width:220px;">
                                {esc(question)}
                            </div>
                            <div>{badge_html(label, variant)}</div>
                        </div>
                        <div style="display:flex;flex-wrap:wrap;gap:0.8rem;margin-top:0.45rem;font-size:0.76rem;color:#777777;">
                            <span class="ch-mono">ID: {esc(eid[:8])}…</span>
                            <span>Submitted: {esc(created_at)}</span>
                            <span>Email: {esc(email_addr)}</span>
                            <span>Category: {esc(rec.get("category", "general"))}</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with btn_col:
                st.markdown("<div style='height:0.55rem;'></div>", unsafe_allow_html=True)
                is_selected = str((st.session_state.get("history_selected_record") or {}).get("id", "")) == eid
                if st.button(
                    "Selected" if is_selected else "Inspect",
                    key=f"history_inspect_{eid}",
                    type="primary" if is_selected else "secondary",
                    use_container_width=True,
                ):
                    fresh, fetch_err = get_enquiry(eid)
                    if fetch_err:
                        st.error(fetch_err)
                    elif fresh:
                        st.session_state["history_selected_record"] = fresh
                        st.rerun()

    selected = st.session_state.get("history_selected_record")
    if selected:
        st.divider()
        hdr_l, hdr_r = st.columns([4, 1])
        with hdr_l:
            st.markdown(
                f'<div class="ch-section-title" style="margin-top:0;">Enquiry Detail · <span class="ch-mono">{esc(selected.get("id", ""))}</span></div>',
                unsafe_allow_html=True,
            )
        with hdr_r:
            if st.button("Close detail", key="history_close_detail", use_container_width=True):
                st.session_state.pop("history_selected_record", None)
                st.rerun()
        render_enquiry_result(selected, show_question=True, key_prefix=f"hist_{selected.get('id', 'x')}")
