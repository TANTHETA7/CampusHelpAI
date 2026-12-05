"""Staff Review Desk, Approval Workflow, IMAP Verification & Audit view."""

from __future__ import annotations

import uuid

import streamlit as st

from frontend.api_client import (
    get_review_queue,
    list_audit_events,
    submit_review_decision,
    verify_email_receipt,
)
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

TERMINAL_STATUSES = {"approved", "rejected"}


def _prefill_verify_id(enquiry_id: str) -> None:
    st.session_state["staff_verify_id_input"] = enquiry_id


def render_staff_view() -> None:
    """Render the Staff Review Desk (requires staff or admin role)."""
    user = st.session_state.get("auth_user") or {}
    role = user.get("role", "student")

    render_page_header(
        kicker="Administrative Workspace",
        title="Staff Review Desk",
        description=(
            "Audit AI-generated draft responses, inspect verified policy chunks and conflict flags, "
            "authorize official university responses, verify IMAP email delivery, and inspect immutable audit logs."
        ),
    )

    if role not in {"staff", "admin"}:
        render_callout(
            "Staff role required",
            "Your account role is 'student'. Sign in with a staff or admin account to review enquiries and issue official decisions.",
            variant="warn",
        )
        return

    if "staff_decided_ids" not in st.session_state:
        st.session_state["staff_decided_ids"] = set()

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

    top_left, top_right = st.columns([4, 1])
    with top_left:
        st.markdown('<div class="ch-section-title" style="margin-top:0;">Review Queue Overview</div>', unsafe_allow_html=True)
    with top_right:
        if st.button("Refresh queue", key="staff_refresh_btn", use_container_width=True):
            st.rerun()

    queue_data, api_err = get_review_queue()
    if api_err:
        st.error(f"Could not load review queue: {api_err}")
        return

    queue_data = queue_data or {}
    all_items = queue_data.get("items") or []
    pending = [r for r in all_items if r.get("status") not in TERMINAL_STATUSES]
    approved = [r for r in all_items if r.get("status") == "approved"]
    rejected = [r for r in all_items if r.get("status") == "rejected"]

    st.markdown(
        f"""
        <div class="ch-stat-grid">
            <div class="ch-stat-card">
                <div class="ch-stat-label">Pending Review</div>
                <div class="ch-stat-value">{queue_data.get("pending_count", len(pending))}</div>
                <div class="ch-stat-sub">Awaiting staff decision</div>
            </div>
            <div class="ch-stat-card">
                <div class="ch-stat-label">Approved</div>
                <div class="ch-stat-value">{queue_data.get("approved_count", len(approved))}</div>
                <div class="ch-stat-sub">Official staff authorization</div>
            </div>
            <div class="ch-stat-card">
                <div class="ch-stat-label">Rejected</div>
                <div class="ch-stat-value">{queue_data.get("rejected_count", len(rejected))}</div>
                <div class="ch-stat-sub">No email dispatched</div>
            </div>
            <div class="ch-stat-card">
                <div class="ch-stat-label">Total Recorded</div>
                <div class="ch-stat-value">{queue_data.get("total_count", len(all_items))}</div>
                <div class="ch-stat-sub">Organization scope</div>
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

    selected_item = None
    if not visible_items:
        render_empty_state(
            "No enquiries in this queue" if queue_filter == "Pending review" else f"No {queue_filter.lower()} enquiries",
            "Enquiries matching this review stage will appear here automatically.",
        )
    else:
        selected_id = st.session_state.get("staff_selected_id")
        visible_ids = [str(item.get("id")) for item in visible_items]
        if selected_id not in visible_ids:
            selected_id = visible_ids[0]
            st.session_state["staff_selected_id"] = selected_id

        st.caption(f"Showing {len(visible_items)} record(s) in {queue_filter}")
        for item in visible_items:
            eid = str(item.get("id", ""))
            question = item.get("question", "Untitled enquiry")
            status = item.get("status", "unknown")
            requires_human = bool(item.get("requires_human_review", True))
            reason = item.get("escalation_reason") or "Eligible draft awaiting staff authorization"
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
                            <div>{badge_html(label, variant)}</div>
                        </div>
                        <div style="font-size:0.8rem;color:#A0A0A0;margin-top:0.38rem;line-height:1.45;">
                            <strong style="color:#777777;font-weight:500;">Escalation / Note:</strong> {esc(reason)}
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

        selected_item = next((x for x in visible_items if str(x.get("id")) == selected_id), None)

    if selected_item:
        eid = str(selected_item.get("id", ""))
        is_pending = selected_item.get("status") not in TERMINAL_STATUSES
        already_decided = eid in st.session_state["staff_decided_ids"]

        st.divider()
        st.markdown(
            f'<div class="ch-section-title" style="margin-top:0;">Review Detail · <span class="ch-mono">{esc(eid)}</span></div>',
            unsafe_allow_html=True,
        )

        if is_pending and not already_decided:
            st.markdown(
                f"""
                <div class="ch-card-elevated" style="margin-bottom:1rem;">
                    <div style="font-size:0.76rem;font-weight:600;text-transform:uppercase;letter-spacing:0.05em;color:#A0A0A0;margin-bottom:0.25rem;">
                        Staff Decision Controls · Signed in as {esc(user.get("full_name", "Staff"))}
                    </div>
                    <div style="font-size:0.83rem;color:#777777;">
                        Provide a mandatory decision reason before authorizing an official response or rejecting the draft.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            decision_reason = st.text_input(
                "Decision reason (required, min 3 chars)",
                placeholder="e.g. Verified against active Academic Regulation REG-ATT-2026-01.",
                key=f"staff_reason_{eid}",
            )

            b_col1, b_col2, _ = st.columns([1.2, 1.2, 2])
            with b_col1:
                if st.button("Approve & Authorize", key=f"approve_init_{eid}", type="primary", use_container_width=True):
                    if len((decision_reason or "").strip()) < 3:
                        st.warning("Enter a decision reason (at least 3 characters) first.")
                    else:
                        st.session_state["staff_confirm_action"] = {"enquiry_id": eid, "decision": "approve"}
            with b_col2:
                if st.button("Reject Draft", key=f"reject_init_{eid}", type="secondary", use_container_width=True):
                    if len((decision_reason or "").strip()) < 3:
                        st.warning("Enter a decision reason (at least 3 characters) first.")
                    else:
                        st.session_state["staff_confirm_action"] = {"enquiry_id": eid, "decision": "reject"}

            confirm = st.session_state.get("staff_confirm_action")
            if confirm and confirm.get("enquiry_id") == eid:
                action = confirm["decision"]
                recipient = selected_item.get("student_email") or "student"
                if action == "approve":
                    render_callout(
                        "Confirm official approval",
                        f"Approving records your reviewer identity and timestamp, marks the response official, and dispatches email to {recipient} if SMTP is configured.",
                        variant="info",
                    )
                else:
                    render_callout(
                        "Confirm draft rejection",
                        "Rejecting closes this enquiry as rejected. No email will be sent.",
                        variant="warn",
                    )

                c_col1, c_col2, _ = st.columns([1.2, 1, 2.5])
                with c_col1:
                    confirm_label = "Confirm Approve" if action == "approve" else "Confirm Reject"
                    if st.button(confirm_label, key=f"confirm_exec_{action}_{eid}", type="primary", use_container_width=True):
                        if eid in st.session_state["staff_decided_ids"] or st.session_state.get("staff_in_flight") == eid:
                            st.info("Decision is already being processed.")
                        else:
                            st.session_state["staff_in_flight"] = eid
                            idem_key = st.session_state.setdefault(f"staff_idem_{eid}", str(uuid.uuid4()))
                            with st.spinner("Recording immutable decision..."):
                                out, dec_err = submit_review_decision(
                                    enquiry_id=eid,
                                    decision=action,
                                    reason=(decision_reason or "").strip(),
                                    idempotency_key=idem_key,
                                )
                            st.session_state.pop("staff_in_flight", None)
                            st.session_state.pop("staff_confirm_action", None)

                            if dec_err:
                                st.error(f"Decision failed: {dec_err}")
                            else:
                                st.session_state["staff_decided_ids"].add(eid)
                                if action == "approve":
                                    dispatch = ((out or {}).get("latest_email_delivery") or {}).get("dispatch_status", "not_configured")
                                    st.session_state["staff_verify_id_input"] = eid
                                    st.session_state["staff_flash"] = {
                                        "kind": "success",
                                        "message": f"Official approval recorded for {eid}. Email dispatch status: {dispatch}.",
                                    }
                                else:
                                    st.session_state["staff_flash"] = {
                                        "kind": "warning",
                                        "message": f"Draft {eid} rejected. No email was sent.",
                                    }
                                st.rerun()
                with c_col2:
                    if st.button("Cancel", key=f"confirm_cancel_{eid}", use_container_width=True):
                        st.session_state.pop("staff_confirm_action", None)
                        st.rerun()
        elif selected_item.get("status") == "approved":
            _, q_col2 = st.columns([3, 1.3])
            with q_col2:
                st.button(
                    "Load into IMAP verifier",
                    key=f"load_verify_{eid}",
                    on_click=_prefill_verify_id,
                    args=(eid,),
                    use_container_width=True,
                )

        render_enquiry_result(selected_item, show_question=True, key_prefix=f"staff_{eid}")

    # IMAP Verification Panel
    st.divider()
    st.markdown(
        '<div class="ch-section-title" style="margin-top:0;">Email Receipt Verification (IMAP)</div>'
        '<div class="ch-section-sub">Check the configured IMAP inbox for an approved enquiry reference. Approval alone does not guarantee delivery.</div>',
        unsafe_allow_html=True,
    )

    if "staff_verify_id_input" not in st.session_state:
        st.session_state["staff_verify_id_input"] = str(approved[0]["id"]) if approved else ""

    if approved:
        quick_options = {
            f"{str(a['id'])[:8]}… · {a.get('question', '')[:65]}": str(a["id"])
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
            "Approved Enquiry ID to verify",
            key="staff_verify_id_input",
            placeholder="Paste full approved enquiry UUID",
        )
    with v_col2:
        st.markdown("<div style='height:1.7rem;'></div>", unsafe_allow_html=True)
        check_clicked = st.button("Check IMAP inbox", key="staff_verify_email_btn", type="primary", use_container_width=True)

    if check_clicked:
        cleaned_vid = (verify_id or "").strip()
        if not cleaned_vid:
            st.warning("Enter an Enquiry ID to verify.")
        else:
            with st.spinner("Searching configured IMAP inbox..."):
                v_res, v_err = verify_email_receipt(cleaned_vid)
            if v_err:
                st.error(v_err)
            elif v_res is not None:
                st.session_state["staff_last_verify_result"] = v_res

    last_v = st.session_state.get("staff_last_verify_result")
    if last_v:
        if last_v.get("imap_verified"):
            render_callout(
                "Email receipt verified in IMAP inbox",
                f"Checked at {format_timestamp(last_v.get('imap_checked_at'))}.",
                variant="success",
            )
        else:
            detail = last_v.get("verification_detail") or {}
            render_callout(
                "Email receipt not verified",
                detail.get("reason") or "Matching message was not found in the configured inbox.",
                variant="warn",
            )
        with st.expander("Verification response details", expanded=False):
            st.json(last_v)

    # Immutable Audit Trail viewer
    with st.expander("Organization Audit Trail (Recent 50 Events)", expanded=False):
        audits, audit_err = list_audit_events(limit=50)
        if audit_err:
            st.error(audit_err)
        elif not audits:
            st.caption("No audit events recorded yet.")
        else:
            for ev in audits:
                st.markdown(
                    f"""
                    <div class="ch-citation-item" style="padding:0.55rem 0.85rem;">
                        <div class="ch-citation-head">
                            <span>{esc(ev.get("action"))} · <span class="ch-mono" style="color:#A0A0A0;">{esc(ev.get("resource_type"))}:{esc(ev.get("resource_id"))}</span></span>
                            <span class="ch-citation-ref">{esc(ev.get("actor_role"))} · {esc(format_timestamp(ev.get("created_at")))}</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
