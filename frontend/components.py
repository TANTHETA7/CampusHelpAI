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
        "pending_human_review": ("Human review required", "amber"),
        "eligible_for_auto_release": ("Eligible · Pending staff authorization", "blue"),
        "approved": ("Staff Approved (Official)", "green"),
        "rejected": ("Rejected by Staff", "red"),
        "submitted": ("Submitted", "neutral"),
        "processing": ("Processing", "blue"),
        "failed": ("Processing Failed", "red"),
    }
    if status in mapping:
        return mapping[status]
    if requires_human:
        return ("Human review required", "amber")
    return (status or "Unknown", "neutral")


def evidence_badge_meta(evidence_status: str | None) -> tuple[str, str]:
    mapping = {
        "supported": ("Supported", "green"),
        "conflicting": ("Conflicting", "red"),
        "missing_evidence": ("Missing evidence", "amber"),
        "uncertain": ("Uncertain", "amber"),
    }
    return mapping.get((evidence_status or "").lower(), (evidence_status or "unknown", "neutral"))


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


def render_citations(citations: list) -> None:
    """Render citations inside an expandable section."""
    count = len(citations) if citations else 0
    with st.expander(f"Citations & source references ({count})", expanded=True):
        if not citations:
            st.caption("No explicit citations were returned for this response.")
            return
        for item in citations:
            if isinstance(item, dict):
                source = item.get("source") or "Policy document"
                ref = item.get("reference") or ""
                claim = item.get("claim") or ""
                app_status = item.get("approval_status")
                status_chip = badge_html(app_status, "amber" if app_status == "draft" else "neutral") if app_status else ""
                ref_html = f'<span class="ch-citation-ref">{esc(ref)}</span>' if ref else ""
                claim_html = f'<div class="ch-citation-claim">{esc(claim)}</div>' if claim else ""
                st.markdown(
                    f"""
                    <div class="ch-citation-item">
                        <div class="ch-citation-head">
                            <span>{esc(source)} {status_chip}</span>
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
                        <div class="ch-citation-head"><span>{esc(item)}</span></div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


def render_rag_passages(chunks: list[dict]) -> None:
    """Render retrieved RAG passages in an expandable section."""
    count = len(chunks) if chunks else 0
    with st.expander(f"Retrieved RAG passages ({count})", expanded=False):
        if not chunks:
            st.caption("No document passages were retrieved for this query.")
            return
        for idx, chunk in enumerate(chunks, 1):
            source = chunk.get("source_filename") or chunk.get("source") or "Unknown document"
            section = chunk.get("section_heading") or chunk.get("page_or_section") or "Section"
            page_no = chunk.get("page_number")
            loc = f"Page {page_no} · {section}" if page_no else section
            score = chunk.get("relevance_score")
            app_status = chunk.get("approval_status", "active")
            score_badge = (
                badge_html(f"Relevance {score:.3f}", "blue")
                if isinstance(score, (int, float))
                else badge_html(f"Chunk {idx}", "neutral")
            )
            status_badge = badge_html(app_status, "amber" if app_status == "draft" else "neutral")
            content = chunk.get("content") or chunk.get("text") or ""
            st.markdown(
                f"""
                <div class="ch-passage-card">
                    <div class="ch-passage-meta">
                        <span class="ch-passage-source">{esc(source)} · <span style="color:#A0A0A0;font-weight:400;">{esc(loc)}</span></span>
                        <span style="display:flex;gap:0.35rem;">{status_badge}{score_badge}</span>
                    </div>
                    <div class="ch-passage-text">{esc(content)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_specialist_trace(
    specialist_summary: dict | None,
    agent_steps: list[dict] | None = None,
    *,
    key_prefix: str = "trace",
) -> None:
    """Render multi-agent verification, conflict analysis, and execution provenance."""
    summary = specialist_summary or {}
    steps = agent_steps or []
    orch_status = summary.get("orchestration_status", "unknown")
    total_ms = summary.get("total_latency_ms")

    label = f"Multi-agent verification & provenance · {orch_status}"
    if isinstance(total_ms, (int, float)):
        label += f" ({total_ms:.0f} ms)"

    with st.expander(label, expanded=False):
        if not summary and not steps:
            st.caption("No multi-agent execution trace recorded.")
            return

        verification = summary.get("verification") or {}
        conflicts = summary.get("conflict_analysis") or {}
        supported_facts = verification.get("supported_facts") or []
        unsupported_gaps = verification.get("unsupported_gaps") or []
        conflict_list = conflicts.get("conflicts") or []

        if conflict_list:
            for item in conflict_list:
                render_callout("Detected policy conflict", str(item), variant="warn")

        if unsupported_gaps:
            for gap in unsupported_gaps:
                render_callout("Evidence gap", str(gap), variant="info")

        if supported_facts:
            st.markdown('<div class="ch-section-title" style="margin-top:0.5rem;">Verified facts</div>', unsafe_allow_html=True)
            for fact in supported_facts:
                st.markdown(
                    f"""
                    <div class="ch-citation-item">
                        <div class="ch-citation-head">
                            <span>{esc(fact.get("source", "Policy"))}</span>
                            <span class="ch-citation-ref">{esc(fact.get("reference", ""))}</span>
                        </div>
                        <div class="ch-citation-claim">{esc(fact.get("claim", ""))}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        if steps:
            st.markdown('<div class="ch-section-title" style="margin-top:0.7rem;">Agent execution steps</div>', unsafe_allow_html=True)
            for step in steps:
                st_name = step.get("agent_name", "Agent")
                st_status = step.get("status", "unknown")
                st_var = "green" if st_status == "success" else ("amber" if st_status in {"retried", "fallback"} else "red")
                lat = step.get("latency_ms", 0.0)
                attempts = step.get("attempt_count", 1)
                err = step.get("error_detail")
                err_html = f'<div style="color:#DC8D8D;font-size:0.75rem;margin-top:0.25rem;">{esc(err)}</div>' if err else ""
                st.markdown(
                    f"""
                    <div class="ch-citation-item" style="padding:0.55rem 0.8rem;">
                        <div class="ch-citation-head">
                            <span>{esc(step.get("step_index", ""))}. {esc(st_name)}</span>
                            <span style="display:flex;gap:0.35rem;align-items:center;">
                                {badge_html(st_status, st_var)}
                                <span class="ch-citation-ref">{lat:.0f} ms · {attempts} attempt(s)</span>
                            </span>
                        </div>
                        {err_html}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        if st.toggle("Inspect raw specialist JSON", value=False, key=f"{key_prefix}_raw_trace"):
            st.json({"specialist_summary": summary, "agent_steps": steps})


def render_review_status_banner(record: dict) -> None:
    """Render an unambiguous authorization banner distinguishing AI drafts from staff decisions."""
    status = record.get("status", "")
    official = bool(record.get("official_decision", False))
    requires_human = bool(record.get("requires_human_review", True))
    escalation_reason = record.get("escalation_reason") or ""
    decision = record.get("review_decision")
    email_delivery = record.get("latest_email_delivery")

    if status == "rejected":
        by = (decision or {}).get("reviewer_name", "Staff reviewer")
        reason = (decision or {}).get("reason", "")
        msg = f"Rejected by {by}. Reason: {reason}. No email was sent."
        render_callout("Rejected by staff — not an official response", msg, variant="error")
        return

    if status == "approved" and official:
        by = (decision or {}).get("reviewer_name", "Staff reviewer")
        reason = (decision or {}).get("reason", "")
        parts = [f"Authorized by {by} ({format_timestamp((decision or {}).get('decided_at'))})."]
        if reason:
            parts.append(f"Decision note: {reason}.")
        if email_delivery:
            parts.append(f"Email dispatch: {email_delivery.get('dispatch_status')}.")
            if email_delivery.get("imap_verified"):
                parts.append("IMAP delivery verified.")
        render_callout("Official staff-authorized response", " ".join(parts), variant="success")
        return

    if requires_human or status == "pending_human_review":
        reason_text = escalation_reason or "Escalated for mandatory staff review."
        render_callout(
            "AI Draft — Human staff review required (Not an official university decision)",
            f"Pending staff authorization. Escalation reason: {reason_text}",
            variant="warn",
        )
    else:
        render_callout(
            "AI Draft — Eligible for review (Not an official university decision until staff authorizes)",
            "Evidence passed automated checks, but this response remains an AI-generated draft until reviewed by staff.",
            variant="info",
        )


def render_enquiry_result(record: dict, *, show_question: bool = False, key_prefix: str = "res") -> None:
    """Render the full Notion-inspired enquiry result panel."""
    enquiry_id = str(record.get("id", "—"))
    confidence = float(record.get("confidence_score", 0.0) or 0.0)
    ev_status = record.get("evidence_status", "uncertain")
    status = record.get("status", "pending_human_review")
    requires_human = bool(record.get("requires_human_review", True))
    created_at = format_timestamp(record.get("created_at"))
    student_email = record.get("student_email")
    category = record.get("category", "general")

    status_label, status_var = status_badge_meta(status, requires_human)
    ev_label, ev_var = evidence_badge_meta(ev_status)

    if show_question and record.get("question"):
        st.markdown(
            f"""
            <div class="ch-card" style="padding:0.9rem 1.1rem;margin-bottom:0.8rem;">
                <div style="font-size:0.73rem;text-transform:uppercase;letter-spacing:0.05em;color:#777777;margin-bottom:0.3rem;">
                    Student question · {esc(category)}
                </div>
                <div style="font-size:0.96rem;font-weight:500;color:#E6E6E6;line-height:1.45;">{esc(record.get("question"))}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(
        f"""
        <div class="ch-stat-grid">
            <div class="ch-stat-card">
                <div class="ch-stat-label">Enquiry ID</div>
                <div class="ch-stat-value ch-mono" style="font-size:0.82rem;word-break:break-all;">{esc(enquiry_id)}</div>
                <div class="ch-stat-sub">{esc(created_at)}</div>
            </div>
            <div class="ch-stat-card">
                <div class="ch-stat-label">Confidence</div>
                <div class="ch-stat-value">{confidence:.0%}</div>
                <div class="ch-stat-sub">Verification score</div>
            </div>
            <div class="ch-stat-card">
                <div class="ch-stat-label">Evidence</div>
                <div class="ch-stat-value" style="font-size:1rem;margin-top:0.35rem;">{badge_html(ev_label, ev_var)}</div>
                <div class="ch-stat-sub">Ground-truth check</div>
            </div>
            <div class="ch-stat-card">
                <div class="ch-stat-label">Authorization</div>
                <div class="ch-stat-value" style="font-size:0.96rem;margin-top:0.35rem;">{badge_html(status_label, status_var)}</div>
                <div class="ch-stat-sub">{esc(student_email or "—")}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    render_review_status_banner(record)

    answer_text = record.get("ai_answer") or "No answer generated."
    st.markdown(
        f"""
        <div class="ch-card">
            <div style="font-size:0.73rem;font-weight:600;text-transform:uppercase;letter-spacing:0.05em;color:#777777;margin-bottom:0.45rem;">
                {"Official Response" if record.get("official_decision") else "AI-Generated Draft Response"}
            </div>
            <div class="ch-answer-body">{esc(answer_text).replace(chr(10), "<br/>")}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown('<div class="ch-section-title">Evidence & Multi-Agent Trace</div>', unsafe_allow_html=True)
    render_citations(record.get("citations") or [])
    render_rag_passages(record.get("retrieved_chunks") or [])
    render_specialist_trace(
        record.get("specialist_summary") or {},
        record.get("agent_steps") or [],
        key_prefix=key_prefix,
    )
