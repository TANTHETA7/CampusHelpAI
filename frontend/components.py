"""Reusable Notion-inspired UI components for CampusHelpAI."""

from __future__ import annotations

import html
from datetime import datetime

import streamlit as st


def esc(value: object) -> str:
    """Safely HTML-escape any value for use in HTML templates."""
    if value is None:
        return ""
    return html.escape(str(value))


def format_timestamp(iso_str: str | None) -> str:
    """Format an ISO-8601 timestamp cleanly, returning '—' when unavailable."""
    if not iso_str:
        return "—"
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.strftime("%d %b %Y, %H:%M UTC")
    except Exception:
        return str(iso_str)


def status_badge_meta(status: str | None, requires_human: bool | None = None) -> tuple[str, str]:
    """Return (human_label, badge_variant) for an enquiry status."""
    mapping = {
        "pending_approval": ("Human review required", "amber"),
        "ready_for_approval": ("Ready for staff review", "blue"),
        "approved_waiting_email": ("Approved · Email queued", "green"),
        "email_sent": ("Approved · Email sent", "green"),
        "rejected": ("Rejected", "red"),
    }
    if status in mapping:
        return mapping[status]
    if requires_human:
        return ("Human review required", "amber")
    return (status or "Unknown", "neutral")


def a2a_badge_meta(a2a_status: str | None) -> tuple[str, str]:
    """Return (label, badge_variant) for an A2A specialist status."""
    norm = (a2a_status or "unknown").lower()
    if norm in {"completed", "success", "ok"}:
        return (a2a_status or "completed", "green")
    if norm in {"failed", "error", "unavailable"}:
        return (a2a_status or "failed", "red")
    return (a2a_status or "unknown", "neutral")


def badge_html(label: str, variant: str = "neutral") -> str:
    """Return an inline HTML badge span."""
    return f'<span class="ch-badge ch-badge-{esc(variant)}">{esc(label)}</span>'


def render_page_header(kicker: str, title: str, description: str) -> None:
    """Render a minimal Notion-style workspace page header."""
    st.markdown(
        f"""
        <div class="ch-page-header">
            <div class="ch-page-kicker">{esc(kicker)}</div>
            <h1 class="ch-page-title">{esc(title)}</h1>
            <div class="ch-page-desc">{esc(description)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_callout(title: str, body: str, variant: str = "info") -> None:
    """Render a Notion-inspired callout block."""
    cls_map = {
        "info": "ch-callout-info",
        "warn": "ch-callout-warn",
        "warning": "ch-callout-warn",
        "success": "ch-callout-success",
        "error": "ch-callout-error",
    }
    variant_cls = cls_map.get(variant, "ch-callout-info")
    st.markdown(
        f"""
        <div class="ch-callout {variant_cls}">
            <div>
                <div class="ch-callout-title">{esc(title)}</div>
                <div class="ch-callout-text">{esc(body)}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_empty_state(title: str, description: str) -> None:
    """Render a clean, honest empty-state card."""
    st.markdown(
        f"""
        <div class="ch-empty">
            <div class="ch-empty-title">{esc(title)}</div>
            <div class="ch-empty-desc">{esc(description)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_citations(citations: list, key_prefix: str = "cit") -> None:
    """Render citations inside an expandable section supporting both dict and string formats."""
    count = len(citations) if citations else 0
    with st.expander(f"Citations & source references ({count})", expanded=True):
        if not citations:
            st.caption("No explicit citations were returned for this response.")
            return
        for item in citations:
            if isinstance(item, dict):
                source = item.get("source") or item.get("document") or "Policy document"
                ref = item.get("reference") or item.get("page_or_section") or item.get("section") or ""
                claim = item.get("claim") or item.get("quote") or ""
                ref_html = f'<span class="ch-citation-ref">{esc(ref)}</span>' if ref else ""
                claim_html = f'<div class="ch-citation-claim">{esc(claim)}</div>' if claim else ""
                st.markdown(
                    f"""
                    <div class="ch-citation-item">
                        <div class="ch-citation-head">
                            <span>{esc(source)}</span>
                            {ref_html}
                        </div>
                        {claim_html}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    f"""
                    <div class="ch-citation-item">
                        <div class="ch-citation-head">
                            <span>{esc(item)}</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


def render_rag_passages(passages: list[dict]) -> None:
    """Render retrieved RAG passages in an expandable section."""
    count = len(passages) if passages else 0
    with st.expander(f"Retrieved RAG passages ({count})", expanded=False):
        if not passages:
            st.caption("No document passages were retrieved for this query.")
            return
        for idx, passage in enumerate(passages, 1):
            source = passage.get("source", "Unknown document")
            section = passage.get("page_or_section", "Section")
            score = passage.get("score")
            score_badge = (
                badge_html(f"Similarity {score:.4f}", "blue")
                if isinstance(score, (int, float))
                else badge_html(f"Passage {idx}", "neutral")
            )
            text = passage.get("text", "")
            st.markdown(
                f"""
                <div class="ch-passage-card">
                    <div class="ch-passage-meta">
                        <span class="ch-passage-source">{esc(source)} · <span style="color:#A0A0A0;font-weight:400;">{esc(section)}</span></span>
                        {score_badge}
                    </div>
                    <div class="ch-passage-text">{esc(text)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_a2a_specialist(
    a2a_result: dict | None,
    a2a_status: str | None = None,
    key_prefix: str = "a2a",
) -> None:
    """Render the separate A2A policy specialist analysis in an expandable panel."""
    a2a_result = a2a_result or {}
    label, variant = a2a_badge_meta(a2a_status)
    with st.expander(f"A2A Policy Specialist response · {label}", expanded=False):
        if not a2a_result:
            st.caption("No A2A specialist payload was recorded for this enquiry.")
            return

        specialist_name = a2a_result.get("specialist", "Campus Policy Specialist")
        summary = a2a_result.get("specialist_summary", "No summary provided.")
        missing_ev = a2a_result.get("missing_evidence")
        conflicts = a2a_result.get("possible_conflicts") or []
        facts = a2a_result.get("supported_facts") or []
        error_msg = a2a_result.get("error")
        reviewed_at = format_timestamp(a2a_result.get("reviewed_at"))
        ev_count = a2a_result.get("evidence_received")

        missing_badge = (
            badge_html("Missing evidence: Yes", "amber")
            if missing_ev
            else badge_html("Missing evidence: No", "green")
        )
        conflict_badge = (
            badge_html(f"Conflicts flagged: {len(conflicts)}", "red")
            if conflicts
            else badge_html("No conflicts flagged", "neutral")
        )
        ev_badge = (
            badge_html(f"Evidence received: {ev_count}", "neutral")
            if ev_count is not None
            else ""
        )

        st.markdown(
            f"""
            <div class="ch-card-elevated">
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.5rem;margin-bottom:0.5rem;">
                    <strong style="font-size:0.88rem;color:#E6E6E6;">{esc(specialist_name)}</strong>
                    <div style="display:flex;flex-wrap:wrap;gap:0.4rem;">
                        {badge_html(f"Status: {label}", variant)}
                        {missing_badge}
                        {conflict_badge}
                        {ev_badge}
                    </div>
                </div>
                <div style="font-size:0.86rem;color:#A0A0A0;line-height:1.55;">{esc(summary)}</div>
                <div style="font-size:0.75rem;color:#777777;margin-top:0.45rem;">Reviewed at: {esc(reviewed_at)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if error_msg:
            render_callout("A2A transport error", str(error_msg), variant="error")

        if conflicts:
            for conflict in conflicts:
                render_callout("Possible policy conflict", str(conflict), variant="warn")

        if facts:
            st.markdown('<div class="ch-section-title" style="margin-top:0.65rem;">Supported facts</div>', unsafe_allow_html=True)
            for fact in facts:
                if isinstance(fact, dict):
                    claim = fact.get("claim", "")
                    citation = fact.get("citation", "")
                    st.markdown(
                        f"""
                        <div class="ch-citation-item">
                            <div class="ch-citation-head">
                                <span>{esc(citation or "Supported claim")}</span>
                            </div>
                            <div class="ch-citation-claim">{esc(claim)}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                else:
                    st.write(fact)

        if st.toggle("Inspect raw A2A JSON payload", value=False, key=f"{key_prefix}_raw_a2a"):
            st.json(a2a_result)


def render_review_status_banner(record: dict) -> None:
    """Render an unambiguous review/approval status banner using actual backend fields."""
    status = record.get("status", "")
    requires_human = bool(record.get("requires_human", False))
    escalation_reason = record.get("escalation_reason") or ""
    decision = record.get("decision")

    if status == "rejected":
        by = (decision or {}).get("staff_name", "Staff reviewer")
        comment = (decision or {}).get("comment")
        msg = f"Rejected by {by}."
        if comment:
            msg += f" Note: {comment}"
        render_callout("Response rejected — no email sent", msg, variant="error")
        return

    if status in {"approved_waiting_email", "email_sent"}:
        by = (decision or {}).get("staff_name", "Staff reviewer")
        email_status = record.get("email_status") or status
        parts = [f"Approved by {by}.", f"Delivery state: {email_status}."]
        if record.get("email_receipt_verified") is True:
            parts.append("IMAP receipt has been verified.")
        if (decision or {}).get("comment"):
            parts.append(f"Note: {decision['comment']}")
        render_callout("Staff approved", " ".join(parts), variant="success")
        return

    if requires_human:
        reason_text = escalation_reason or "Escalated for human staff review by the workflow gate."
        render_callout(
            "Human staff approval required",
            f"This response is pending staff review and has not been approved. Reason: {reason_text}",
            variant="warn",
        )
    else:
        render_callout(
            "Awaiting standard staff review",
            "No policy conflict or missing-evidence flag was raised, but responses still await staff review before email delivery.",
            variant="info",
        )


def render_enquiry_result(record: dict, show_question: bool = False, key_prefix: str = "res") -> None:
    """Render the full Notion-inspired result block for a single enquiry record."""
    enquiry_id = record.get("enquiry_id", "—")
    confidence = float(record.get("confidence", 0.0) or 0.0)
    a2a_status = record.get("a2a_status", "unknown")
    status = record.get("status", "pending_approval")
    requires_human = bool(record.get("requires_human", False))
    created_at = format_timestamp(record.get("created_at"))
    student_email = record.get("student_email")

    status_label, status_var = status_badge_meta(status, requires_human)
    a2a_label, a2a_var = a2a_badge_meta(a2a_status)

    if show_question and record.get("question"):
        st.markdown(
            f"""
            <div class="ch-card" style="padding:0.9rem 1.1rem;margin-bottom:0.8rem;">
                <div style="font-size:0.73rem;text-transform:uppercase;letter-spacing:0.05em;color:#777777;margin-bottom:0.3rem;">Student question</div>
                <div style="font-size:0.96rem;font-weight:500;color:#E6E6E6;line-height:1.45;">{esc(record.get("question"))}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Status metrics row
    st.markdown(
        f"""
        <div class="ch-stat-grid">
            <div class="ch-stat-card">
                <div class="ch-stat-label">Enquiry ID</div>
                <div class="ch-stat-value ch-mono" style="font-size:0.86rem;word-break:break-all;">{esc(enquiry_id)}</div>
                <div class="ch-stat-sub">{esc(created_at)}</div>
            </div>
            <div class="ch-stat-card">
                <div class="ch-stat-label">Confidence</div>
                <div class="ch-stat-value">{confidence:.0%}</div>
                <div class="ch-stat-sub">Reviewer score</div>
            </div>
            <div class="ch-stat-card">
                <div class="ch-stat-label">A2A Exchange</div>
                <div class="ch-stat-value" style="font-size:1rem;margin-top:0.35rem;">{badge_html(a2a_label, a2a_var)}</div>
                <div class="ch-stat-sub">Policy specialist</div>
            </div>
            <div class="ch-stat-card">
                <div class="ch-stat-label">Review Status</div>
                <div class="ch-stat-value" style="font-size:1rem;margin-top:0.35rem;">{badge_html(status_label, status_var)}</div>
                <div class="ch-stat-sub">{esc(student_email or "No email")}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    render_review_status_banner(record)

    # AI response panel
    answer_text = record.get("answer") or "No answer returned."
    agents = record.get("agents") or []
    agents_html = ""
    if agents:
        agents_badges = " ".join(badge_html(a, "neutral") for a in agents)
        agents_html = f'<div style="margin-top:0.85rem;padding-top:0.65rem;border-top:1px solid #2C2C2C;display:flex;flex-wrap:wrap;align-items:center;gap:0.4rem;"><span style="font-size:0.74rem;color:#777777;margin-right:0.25rem;">Agents:</span>{agents_badges}</div>'

    st.markdown(
        f"""
        <div class="ch-card">
            <div style="font-size:0.73rem;font-weight:600;text-transform:uppercase;letter-spacing:0.05em;color:#777777;margin-bottom:0.45rem;">AI-Generated Response</div>
            <div class="ch-answer-body">{esc(answer_text).replace(chr(10), "<br/>")}</div>
            {agents_html}
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Evidence & specialist analysis
    st.markdown('<div class="ch-section-title">Evidence & Specialist Verification</div>', unsafe_allow_html=True)
    render_citations(record.get("citations") or [], key_prefix=key_prefix)
    render_rag_passages(record.get("passages") or [])
    render_a2a_specialist(record.get("a2a_result") or {}, a2a_status=a2a_status, key_prefix=key_prefix)
