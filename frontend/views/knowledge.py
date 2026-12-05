"""Knowledge & Evidence workspace view grounded in existing docs/ and API evidence."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import streamlit as st

from frontend.api_client import list_enquiries
from frontend.components import (
    badge_html,
    esc,
    render_empty_state,
    render_page_header,
)

DOCS_DIR = Path(__file__).resolve().parents[2] / "docs"


def _load_policy_docs() -> list[dict]:
    """Read existing policy markdown/text files from docs/ (read-only)."""
    if not DOCS_DIR.exists():
        return []
    docs = []
    for path in sorted(DOCS_DIR.glob("*")):
        if path.is_file() and path.suffix.lower() in {".md", ".txt"}:
            content = path.read_text(encoding="utf-8", errors="replace")
            lines = [ln.strip() for ln in content.splitlines() if ln.strip()]
            title = lines[0].lstrip("# ").strip() if lines else path.name
            headings = [ln.lstrip("# ").strip() for ln in lines if ln.startswith("## ")]
            is_conflict_demo = "conflict" in path.name.lower() or "draft" in title.lower()
            docs.append(
                {
                    "filename": path.name,
                    "title": title,
                    "headings": headings,
                    "content": content,
                    "is_conflict_demo": is_conflict_demo,
                }
            )
    return docs


def render_knowledge_view() -> None:
    """Render the Knowledge & Evidence browser."""
    render_page_header(
        kicker="Knowledge Base",
        title="Knowledge & Evidence",
        description=(
            "Inspect the college policy documents indexed by the RAG retriever (`docs/`) "
            "and review which sources appear in recorded enquiry citations."
        ),
    )

    docs = _load_policy_docs()
    records, api_err = list_enquiries()

    # Count real retrieved/cited document occurrences from backend records
    cited_counts: Counter[str] = Counter()
    retrieved_counts: Counter[str] = Counter()
    for rec in records:
        for p in rec.get("passages") or []:
            src = p.get("source")
            if src:
                retrieved_counts[src] += 1
        for c in rec.get("citations") or []:
            if isinstance(c, dict) and c.get("source"):
                cited_counts[c["source"]] += 1
            elif isinstance(c, str):
                for doc in docs:
                    if doc["filename"] in c:
                        cited_counts[doc["filename"]] += 1

    total_sections = sum(len(d["headings"]) for d in docs)
    st.markdown(
        f"""
        <div class="ch-stat-grid">
            <div class="ch-stat-card">
                <div class="ch-stat-label">Policy Documents</div>
                <div class="ch-stat-value">{len(docs)}</div>
                <div class="ch-stat-sub">Indexed from docs/</div>
            </div>
            <div class="ch-stat-card">
                <div class="ch-stat-label">Policy Sections</div>
                <div class="ch-stat-value">{total_sections}</div>
                <div class="ch-stat-sub">Named rule headings</div>
            </div>
            <div class="ch-stat-card">
                <div class="ch-stat-label">Recorded Enquiries</div>
                <div class="ch-stat-value">{len(records) if not api_err else "—"}</div>
                <div class="ch-stat-sub">{"Backend offline" if api_err else "From /api/enquiries"}</div>
            </div>
            <div class="ch-stat-card">
                <div class="ch-stat-label">Passages Retrieved</div>
                <div class="ch-stat-value">{sum(retrieved_counts.values()) if not api_err else "—"}</div>
                <div class="ch-stat-sub">Across recorded enquiries</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    search_term = st.text_input(
        "Filter policy documents by keyword",
        placeholder="Search e.g. attendance, 75%, library, hall ticket, fee...",
        key="knowledge_search_input",
    )

    if not docs:
        render_empty_state(
            "No policy documents found",
            "Expected markdown or text policy documents in the repository docs/ directory.",
        )
        return

    q = (search_term or "").strip().lower()
    matched_docs = [
        d for d in docs
        if not q or q in d["title"].lower() or q in d["filename"].lower() or q in d["content"].lower()
    ]

    if not matched_docs:
        render_empty_state(
            "No documents match that keyword",
            "Try another policy term or clear the filter to view all documents.",
        )
        return

    st.markdown('<div class="ch-section-title">Indexed Policy Documents</div>', unsafe_allow_html=True)

    for doc in matched_docs:
        fname = doc["filename"]
        ret_n = retrieved_counts.get(fname, 0)
        cit_n = cited_counts.get(fname, 0)

        status_badge = (
            badge_html("Draft / Conflict Demo", "amber")
            if doc["is_conflict_demo"]
            else badge_html("Active sample policy", "green")
        )
        evidence_badges = ""
        if not api_err:
            evidence_badges = (
                f"{badge_html(f'Retrieved {ret_n}×', 'neutral')} "
                f"{badge_html(f'Cited {cit_n}×', 'blue')}"
            )

        sections_preview = " · ".join(doc["headings"]) if doc["headings"] else "Document body"

        st.markdown(
            f"""
            <div class="ch-card" style="padding:0.9rem 1.1rem;margin-bottom:0.45rem;">
                <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.75rem;flex-wrap:wrap;">
                    <div>
                        <div style="font-size:0.94rem;font-weight:600;color:#E6E6E6;">{esc(doc["title"])}</div>
                        <div class="ch-mono" style="font-size:0.74rem;color:#777777;margin-top:0.15rem;">docs/{esc(fname)}</div>
                    </div>
                    <div style="display:flex;flex-wrap:wrap;gap:0.35rem;">
                        {status_badge}
                        {evidence_badges}
                    </div>
                </div>
                <div style="font-size:0.8rem;color:#A0A0A0;margin-top:0.5rem;">
                    <strong style="color:#777777;font-weight:500;">Sections:</strong> {esc(sections_preview)}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.expander(f"Read {fname}", expanded=False):
            st.markdown(doc["content"])
