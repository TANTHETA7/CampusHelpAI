"""Staff Review Desk & Email Receipt Verification workspace view."""

from __future__ import annotations

import streamlit as st

from frontend.api_client import list_enquiries, submit_decision, verify_email_receipt
from frontend.components import (
    badge_html,
    esc,
    format_timestamp,
    render_callout,
    render_empty_state,
    render_enquiry_result,
    render_page_header,
    status_badge_meta,
)

TERMINAL_STATUSES = {"rejected", "approved_waiting_email", "email_sent"}


def _prefill_verify_id(enquiry_id: str) -> None:
    """Safely update the email verification Enquiry ID input via callback."""
    st.session_state["staff_verify_id_input"] = enquiry_id


def render_staff_view() -> None:
    """Render the Staff Review Desk and IMAP Email Receipt Verification workspace."""
    render_page_header(
        kicker="Administrative Workspace",
        title="Staff Review Desk",
        description=(
            "Audit AI-generated draft responses, inspect retrieved policy evidence and A2A conflict flags, "
            "issue approval or rejection decisions, and verify actual IMAP email delivery."
        ),
    )

    if "staff_decided_ids" not in st.session_state:
        st.session_state["staff_decided_ids"] = set()

    # Show persistent flash message across reruns
    flash = st.session_state.pop("staff_flash", None)
    if flash:
        kind = flash.get("kind", "info")
        if kind == "success":
            st.success(flash["message"])
        elif kind == "warning":
            st.warning(flash["message"])
        elif kind == "error":
            st.error(flash["message"])
        else:
            st.info(flash["message"])

    # Fetch live records
    records, api_err = list_enquiries()

    top_left, top_right = st.columns([4, 1])
    with top_left:
        st.markdown(
            '<div class="ch-section-title" style="margin-top:0;">Review Queue Overview</div>',
            unsafe_allow_html=True,
        )
    with top_right:
        if st.button("Refresh queue", key="staff_refresh_btn", use_container_width=True):
            st.rerun()

    if api_err:
        st.error(f"API unavailable: {api_err}")
        records = []

    pending = [r for r in records if r.get("status") not in TERMINAL_STATUSES]
    approved = [r for r in records if r.get("status") in {"approved_waiting_email", "email_sent"}]
    rejected = [r for r in records if r.get("status") == "rejected"]

    # Sort newest first
    pending = sorted(pending, key=lambda r: r.get("created_at") or "", reverse=True)
    approved = sorted(approved, key=lambda r: r.get("created_at") or "", reverse=True)
    rejected = sorted(rejected, key=lambda r: r.get("created_at") or "", reverse=True)

    st.markdown(
        f"""
        <div class="ch-stat-grid">
            <div class="ch-stat-card">
                <div class="ch-stat-label">Pending Review</div>
                <div class="ch-stat-value">{len(pending)}</div>
                <div class="ch-stat-sub">Awaiting staff decision</div>
            </div>
            <div class="ch-stat-card">
                <div class="ch-stat-label">Approved</div>
                <div class="ch-stat-value">{len(approved)}</div>
                <div class="ch-stat-sub">Email workflow triggered</div>
            </div>
            <div class="ch-stat-card">
                <div class="ch-stat-label">Rejected</div>
                <div class="ch-stat-value">{len(rejected)}</div>
                <div class="ch-stat-sub">No email sent</div>
            </div>
            <div class="ch-stat-card">
                <div class="ch-stat-label">Total Recorded</div>
                <div class="ch-stat-value">{len(records)}</div>
                <div class="ch-stat-sub">From backend store</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    queue_filter = st.radio(
        "Queue view",
        options=["Pending review", "Approved", "Rejected"],
        horizontal=True,
        key="staff_queue_filter",
        label_visibility="collapsed",
    )

    if queue_filter == "Pending review":
        visible_items = pending
    elif queue_filter == "Approved":
        visible_items = approved
    else:
        visible_items = rejected

    if not visible_items:
        empty_title = (
            "No enquiries awaiting a decision"
            if queue_filter == "Pending review"
            else f"No {queue_filter.lower()} enquiries"
        )
        empty_desc = (
            "All submitted enquiries have been reviewed, or no enquiries have been submitted yet."
            if queue_filter == "Pending review"
            else "Records matching this status will appear here once staff decisions are saved."
        )
        render_empty_state(empty_title, empty_desc)
        selected_item = None
    else:
        selected_id = st.session_state.get("staff_selected_id")
        visible_ids = [item.get("enquiry_id") for item in visible_items]
        if selected_id not in visible_ids:
            selected_id = visible_ids[0]
            st.session_state["staff_selected_id"] = selected_id

        st.caption(f"Showing {len(visible_items)} record(s) in {queue_filter}")

        for item in visible_items:
            eid = item.get("enquiry_id", "")
            question = item.get("question", "Untitled enquiry")
            status = item.get("status", "unknown")
            requires_human = bool(item.get("requires_human", False))
            reason = item.get("escalation_reason") or "Standard workflow review"
            created_at = format_timestamp(item.get("created_at"))
            label, variant = status_badge_meta(status, requires_human)
            is_selected = eid == selected_id

            border_style = "border-color:#5B82B8;background-color:#282D35;" if is_selected else ""
            row_col, btn_col = st.columns([5, 1.15])
            with row_col:
                st.markdown(
                    f"""
                    <div class="ch-card" style="padding:0.85rem 1rem;margin-bottom:0.45rem;{border_style}">
                        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.75rem;flex-wrap:wrap;">
                            <div style="font-size:0.9rem;font-weight:500;color:#E6E6E6;flex:1;min-width:220px;">
                                {esc(question)}
                            </div>
                            <div style="display:flex;gap:0.4rem;flex-wrap:wrap;">
                                {badge_html(label, variant)}
                            </div>
                        </div>
                        <div style="font-size:0.8rem;color:#A0A0A0;margin-top:0.38rem;line-height:1.45;">
                            <strong style="color:#777777;font-weight:500;">Review reason:</strong> {esc(reason)}
                        </div>
                        <div style="display:flex;flex-wrap:wrap;gap:0.8rem;margin-top:0.42rem;font-size:0.74rem;color:#777777;">
                            <span class="ch-mono">ID: {esc(eid)}</span>
                            <span>Created: {esc(created_at)}</span>
                            <span>Student: {esc(item.get("student_email") or "—")}</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with btn_col:
                st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)
                if st.button(
                    "Reviewing" if is_selected else "Open review",
                    key=f"staff_select_{eid}",
                    type="primary" if is_selected else "secondary",
                    use_container_width=True,
                ):
                    st.session_state["staff_selected_id"] = eid
                    st.session_state.pop("staff_confirm_action", None)
                    st.rerun()

        selected_item = next((x for x in visible_items if x.get("enquiry_id") == selected_id), None)

    if selected_item:
        eid = selected_item.get("enquiry_id", "")
        is_pending = selected_item.get("status") not in TERMINAL_STATUSES
        already_decided_local = eid in st.session_state["staff_decided_ids"]

        st.divider()
        st.markdown(
            f'<div class="ch-section-title" style="margin-top:0;">Review Detail · <span class="ch-mono">{esc(eid)}</span></div>',
            unsafe_allow_html=True,
        )

        # Approval actions panel at top of detail for immediate workflow ergonomics
        if is_pending and not already_decided_local:
            st.markdown(
                """
                <div class="ch-card-elevated" style="margin-bottom:1rem;">
                    <div style="font-size:0.76rem;font-weight:600;text-transform:uppercase;letter-spacing:0.05em;color:#A0A0A0;margin-bottom:0.25rem;">
                        Staff Decision Controls
                    </div>
                    <div style="font-size:0.83rem;color:#777777;">
                        Review the AI draft, citations, and A2A conflict flags below before approving email dispatch or rejecting.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            a_col1, a_col2 = st.columns([1, 2])
            with a_col1:
                staff_name = st.text_input(
                    "Reviewer name",
                    value="Faculty Reviewer",
                    key=f"staff_name_{eid}",
                )
            with a_col2:
                staff_comment = st.text_input(
                    "Review note (optional)",
                    placeholder="Add guidance or reason for approval/rejection...",
                    key=f"staff_comment_{eid}",
                )

            b_col1, b_col2, b_spacer = st.columns([1.2, 1.2, 2])
            with b_col1:
                if st.button(
                    "Approve & Send Email",
                    key=f"approve_init_{eid}",
                    type="primary",
                    use_container_width=True,
                ):
                    st.session_state["staff_confirm_action"] = {
                        "enquiry_id": eid,
                        "decision": "approve",
                    }
            with b_col2:
                if st.button(
                    "Reject Response",
                    key=f"reject_init_{eid}",
                    type="secondary",
                    use_container_width=True,
                ):
                    st.session_state["staff_confirm_action"] = {
                        "enquiry_id": eid,
                        "decision": "reject",
                    }

            confirm = st.session_state.get("staff_confirm_action")
            if confirm and confirm.get("enquiry_id") == eid:
                action = confirm["decision"]
                recipient = selected_item.get("student_email") or "student"
                if action == "approve":
                    render_callout(
                        "Confirm approval & email workflow",
                        f"Approving will record your decision and trigger the n8n approval webhook to email {recipient}. Confirm to proceed.",
                        variant="info",
                    )
                else:
                    render_callout(
                        "Confirm rejection",
                        "Rejecting will close this enquiry as rejected. No email will be sent to the student.",
                        variant="warn",
                    )

                c_col1, c_col2, _ = st.columns([1.2, 1, 2.5])
                with c_col1:
                    confirm_label = "Confirm Approve & Send" if action == "approve" else "Confirm Reject"
                    if st.button(
                        confirm_label,
                        key=f"confirm_exec_{action}_{eid}",
                        type="primary",
                        use_container_width=True,
                    ):
                        # Idempotency guard against rerun / double-click
                        if eid in st.session_state["staff_decided_ids"] or st.session_state.get("staff_in_flight") == eid:
                            st.info("Decision is already being processed.")
                        else:
                            st.session_state["staff_in_flight"] = eid
                            reviewer = (staff_name or "").strip() or "Faculty Reviewer"
                            note = (staff_comment or "").strip()
                            with st.spinner("Recording staff decision..."):
                                out, dec_err = submit_decision(eid, action, reviewer, note)
                            st.session_state.pop("staff_in_flight", None)
                            st.session_state.pop("staff_confirm_action", None)

                            if dec_err:
                                st.error(f"Decision failed: {dec_err}")
                            else:
                                st.session_state["staff_decided_ids"].add(eid)
                                if action == "approve":
                                    email_status = (out or {}).get("email_status", "triggered")
                                    st.session_state["staff_verify_id_input"] = eid
                                    st.session_state["staff_flash"] = {
                                        "kind": "success",
                                        "message": (
                                            f"Approval recorded for {eid}. Backend email status: {email_status}. "
                                            "Use Email Receipt Verification below to confirm actual IMAP inbox delivery."
                                        ),
                                    }
                                else:
                                    st.session_state["staff_flash"] = {
                                        "kind": "warning",
                                        "message": f"Rejection recorded for {eid}. No email was sent.",
                                    }
                                st.rerun()
                with c_col2:
                    if st.button("Cancel", key=f"confirm_cancel_{eid}", use_container_width=True):
                        st.session_state.pop("staff_confirm_action", None)
                        st.rerun()
        else:
            # Show existing decision summary + quick copy to verification if approved
            if selected_item.get("status") in {"approved_waiting_email", "email_sent"}:
                q_col1, q_col2 = st.columns([3, 1.3])
                with q_col2:
                    st.button(
                        "Load into IMAP verifier",
                        key=f"load_verify_{eid}",
                        on_click=_prefill_verify_id,
                        args=(eid,),
                        use_container_width=True,
                    )

        # Full detail view (question, status banner, AI answer, citations, passages, A2A)
        render_enquiry_result(selected_item, show_question=True, key_prefix=f"staff_{eid}")

    # Email receipt verification panel
    st.divider()
    st.markdown(
        '<div class="ch-section-title" style="margin-top:0;">Email Receipt Verification (IMAP)</div>'
        '<div class="ch-section-sub">Verify whether an approved response actually arrived in the configured IMAP test inbox. Approval alone does not guarantee delivery.</div>',
        unsafe_allow_html=True,
    )

    if "staff_verify_id_input" not in st.session_state:
        default_vid = (st.session_state.get("last_enquiry") or {}).get("enquiry_id", "")
        if not default_vid and approved:
            default_vid = approved[0].get("enquiry_id", "")
        st.session_state["staff_verify_id_input"] = default_vid

    if approved:
        quick_options = {
            f"{a['enquiry_id'][:8]}… · {a.get('question', '')[:65]}": a["enquiry_id"]
            for a in approved[:10]
        }
        q_sel_col, q_btn_col = st.columns([3.5, 1.2])
        with q_sel_col:
            chosen_label = st.selectbox(
                "Quick-select an approved enquiry",
                options=list(quick_options.keys()),
                key="staff_approved_quick_select",
            )
        with q_btn_col:
            st.markdown("<div style='height:1.7rem;'></div>", unsafe_allow_html=True)
            st.button(
                "Use selected ID",
                key="staff_use_approved_id_btn",
                on_click=_prefill_verify_id,
                args=(quick_options[chosen_label],),
                use_container_width=True,
            )

    v_col1, v_col2 = st.columns([3.5, 1.2])
    with v_col1:
        verify_id = st.text_input(
            "Enquiry ID to verify",
            key="staff_verify_id_input",
            placeholder="Paste full enquiry UUID (e.g. 8d4bcd69-669b-4a59-a2dc-d38df6331652)",
        )
    with v_col2:
        st.markdown("<div style='height:1.7rem;'></div>", unsafe_allow_html=True)
        check_clicked = st.button(
            "Check test inbox",
            key="staff_verify_email_btn",
            type="primary",
            use_container_width=True,
        )

    if check_clicked:
        cleaned_vid = (verify_id or "").strip()
        if not cleaned_vid:
            st.warning("Enter an Enquiry ID to verify inbox receipt.")
        else:
            with st.spinner("Searching configured IMAP inbox..."):
                v_res, v_err = verify_email_receipt(cleaned_vid)
            if v_err:
                st.error(f"Verification request failed: {v_err}")
            elif v_res is not None:
                st.session_state["staff_last_verify_result"] = {
                    "enquiry_id": cleaned_vid,
                    "result": v_res,
                }

    last_v = st.session_state.get("staff_last_verify_result")
    if last_v:
        res = last_v["result"]
        if res.get("verified"):
            render_callout(
                "Email receipt verified in IMAP inbox",
                f"Matched subject: {res.get('subject') or 'Campus Helpdesk response'} · Method: {res.get('method', 'IMAP inbox search')}. {res.get('note', '')}",
                variant="success",
            )
        else:
            render_callout(
                "Email receipt not verified",
                res.get("reason") or res.get("note") or "Matching message was not found in the configured inbox yet.",
                variant="warn",
            )
        with st.expander("Verification API response details", expanded=False):
            st.json(res)
