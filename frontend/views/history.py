"""My Enquiries workspace view backed by GET /api/enquiries and GET /api/enquiry/{id}."""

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
    """Render the enquiry history & lookup workspace."""
    render_page_header(
        kicker="Enquiry Archive",
        title="My Enquiries",
        description=(
            "Browse submitted enquiries returned by the backend API, filter by email or status, "
            "and inspect full evidence, citations, and staff review decisions."
        ),
    )

    top_left, top_right = st.columns([4, 1])
    with top_left:
        lookup_id = st.text_input(
            "Inspect by Enquiry ID",
            value=st.session_state.get("history_lookup_id", ""),
            placeholder="Paste a full enquiry UUID to fetch via GET /api/enquiry/{id}",
            key="history_lookup_input",
        )
    with top_right:
        st.markdown("<div style='height:1.7rem;'></div>", unsafe_allow_html=True)
        lookup_clicked = st.button(
            "Fetch enquiry",
            key="history_fetch_btn",
            use_container_width=True,
        )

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

    ctrl1, ctrl2, ctrl3, ctrl4 = st.columns([2, 2, 1.5, 1])
    with ctrl1:
        search_q = st.text_input(
            "Search questions or ID",
            placeholder="Filter by keyword or ID...",
            key="history_search_q",
        )
    with ctrl2:
        email_filter = st.text_input(
            "Filter by student email",
            placeholder="e.g. student@example.edu",
            key="history_email_filter",
        )
    with ctrl3:
        status_filter = st.selectbox(
            "Status",
            options=["All statuses", "Pending / In review", "Approved", "Rejected"],
            key="history_status_filter",
        )
    with ctrl4:
        st.markdown("<div style='height:1.7rem;'></div>", unsafe_allow_html=True)
        if st.button("Refresh", key="history_refresh_btn", use_container_width=True):
            st.rerun()

    records, err = list_enquiries()
    if err:
        st.error(f"Could not load enquiries from backend: {err}")
        return

    # Sort newest first when created_at exists
    records = sorted(records, key=lambda r: r.get("created_at") or "", reverse=True)

    filtered = []
    q_low = (search_q or "").strip().lower()
    e_low = (email_filter or "").strip().lower()

    for rec in records:
        if q_low:
            hay = f"{rec.get('question', '')} {rec.get('enquiry_id', '')}".lower()
            if q_low not in hay:
                continue
        if e_low and e_low not in (rec.get("student_email") or "").lower():
            continue
        st_val = rec.get("status", "")
        if status_filter == "Pending / In review" and st_val in {"rejected", "approved_waiting_email", "email_sent"}:
            continue
        if status_filter == "Approved" and st_val not in {"approved_waiting_email", "email_sent"}:
            continue
        if status_filter == "Rejected" and st_val != "rejected":
            continue
        filtered.append(rec)

    if not records:
        render_empty_state(
            "No enquiries recorded yet",
            "Submit a question in Student Enquiries to see persisted enquiry records here.",
        )
        return

    if not filtered:
        render_empty_state(
            "No matching enquiries",
            "Try clearing your search, email, or status filter to view all enquiries.",
        )
    else:
        st.caption(f"Showing {len(filtered)} of {len(records)} recorded enquiries")
        for rec in filtered:
            eid = rec.get("enquiry_id", "")
            question = rec.get("question", "Untitled enquiry")
            status = rec.get("status", "unknown")
            requires_human = bool(rec.get("requires_human", False))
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
                            <span>Raw status: {esc(status)}</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with btn_col:
                st.markdown("<div style='height:0.55rem;'></div>", unsafe_allow_html=True)
                is_selected = (st.session_state.get("history_selected_record") or {}).get("enquiry_id") == eid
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
                f'<div class="ch-section-title" style="margin-top:0;">Enquiry Detail · <span class="ch-mono">{esc(selected.get("enquiry_id", ""))}</span></div>',
                unsafe_allow_html=True,
            )
        with hdr_r:
            if st.button("Close detail", key="history_close_detail", use_container_width=True):
                st.session_state.pop("history_selected_record", None)
                st.rerun()
        render_enquiry_result(selected, show_question=True, key_prefix=f"hist_{selected.get('enquiry_id', 'x')}")
