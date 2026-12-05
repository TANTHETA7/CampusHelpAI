"""Knowledge & Evidence workspace view connected to /api/v1/documents."""

from __future__ import annotations

import streamlit as st

from frontend.api_client import (
    ingest_markdown_document,
    list_documents,
    search_documents,
    upload_policy_file,
)
from frontend.components import (
    badge_html,
    esc,
    format_timestamp,
    render_empty_state,
    render_page_header,
    render_rag_passages,
)


def render_knowledge_view() -> None:
    """Render the organization policy library, semantic search, and staff ingestion panel."""
    user = st.session_state.get("auth_user") or {}
    role = user.get("role", "student")

    render_page_header(
        kicker="Knowledge Base",
        title="Knowledge & Evidence",
        description=(
            "Browse policy documents indexed in PostgreSQL + pgvector for your organization, "
            "run hybrid semantic + keyword retrieval checks, and (for staff/admin) ingest new Markdown or PDF circulars."
        ),
    )

    docs, doc_err = list_documents()
    if doc_err:
        st.error(f"Could not load policy documents: {doc_err}")
        return

    total_chunks = sum(int(d.get("chunk_count", 0)) for d in docs)
    active_count = sum(1 for d in docs if d.get("approval_status") == "active")
    draft_count = sum(1 for d in docs if d.get("approval_status") == "draft")

    st.markdown(
        f"""
        <div class="ch-stat-grid">
            <div class="ch-stat-card">
                <div class="ch-stat-label">Policy Documents</div>
                <div class="ch-stat-value">{len(docs)}</div>
                <div class="ch-stat-sub">Organization scope</div>
            </div>
            <div class="ch-stat-card">
                <div class="ch-stat-label">Indexed Chunks</div>
                <div class="ch-stat-value">{total_chunks}</div>
                <div class="ch-stat-sub">pgvector embeddings</div>
            </div>
            <div class="ch-stat-card">
                <div class="ch-stat-label">Active Circulars</div>
                <div class="ch-stat-value">{active_count}</div>
                <div class="ch-stat-sub">Approved policies</div>
            </div>
            <div class="ch-stat-card">
                <div class="ch-stat-label">Draft Circulars</div>
                <div class="ch-stat-value">{draft_count}</div>
                <div class="ch-stat-sub">Flagged in conflict checks</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if role in {"staff", "admin"}:
        with st.expander("Ingest new policy document (Staff / Admin)", expanded=False):
            mode = st.radio(
                "Input method",
                options=["Upload .md / .pdf file", "Paste Markdown content"],
                horizontal=True,
                key="kb_ingest_mode",
            )
            if mode == "Upload .md / .pdf file":
                with st.form("kb_upload_form"):
                    up_file = st.file_uploader("Policy file (.md, .txt, or .pdf)", type=["md", "txt", "pdf"])
                    c1, c2, c3 = st.columns(3)
                    with c1:
                        up_title = st.text_input("Document title", placeholder="Academic Attendance Policy")
                    with c2:
                        up_domain = st.selectbox("Policy domain", ["general", "attendance", "examinations", "fees", "library"])
                    with c3:
                        up_status = st.selectbox("Approval status", ["active", "draft", "archived"])
                    up_eff = st.text_input("Effective date (optional)", placeholder="01 August 2026")
                    up_btn = st.form_submit_button("Upload & index", type="primary")
                if up_btn:
                    if up_file is None or len(up_title.strip()) < 2:
                        st.warning("Select a file and provide a title.")
                    else:
                        with st.spinner("Chunking, generating Ollama embeddings, and indexing in pgvector..."):
                            res, err = upload_policy_file(
                                file_bytes=up_file.getvalue(),
                                filename=up_file.name,
                                title=up_title.strip(),
                                policy_domain=up_domain,
                                effective_date=up_eff.strip() or None,
                                approval_status=up_status,
                            )
                        if err:
                            st.error(err)
                        elif res:
                            st.success(f"Indexed {res['source_filename']} ({res['chunk_count']} chunks).")
                            st.rerun()
            else:
                with st.form("kb_md_form"):
                    c1, c2 = st.columns(2)
                    with c1:
                        md_title = st.text_input("Document title", placeholder="Library Rules 2026")
                        md_file = st.text_input("Source filename", placeholder="library_rules.md")
                    with c2:
                        md_domain = st.selectbox("Policy domain", ["general", "attendance", "examinations", "fees", "library"], key="md_dom")
                        md_status = st.selectbox("Approval status", ["active", "draft", "archived"], key="md_stat")
                    md_eff = st.text_input("Effective date (optional)", placeholder="01 August 2026", key="md_eff")
                    md_body = st.text_area("Markdown content", height=160, placeholder="# Title\n\n## Section\nPolicy details...")
                    md_btn = st.form_submit_button("Ingest & index", type="primary")
                if md_btn:
                    if len(md_title.strip()) < 2 or len(md_file.strip()) < 3 or len(md_body.strip()) < 20:
                        st.warning("Provide title, filename, and at least 20 characters of policy text.")
                    else:
                        with st.spinner("Chunking, generating Ollama embeddings, and indexing in pgvector..."):
                            res, err = ingest_markdown_document(
                                title=md_title.strip(),
                                source_filename=md_file.strip(),
                                content=md_body,
                                policy_domain=md_domain,
                                effective_date=md_eff.strip() or None,
                                approval_status=md_status,
                            )
                        if err:
                            st.error(err)
                        elif res:
                            st.success(f"Indexed {res['source_filename']} ({res['chunk_count']} chunks).")
                            st.rerun()

    # Semantic + lexical search test bar
    st.markdown('<div class="ch-section-title">Hybrid Vector Retrieval Test</div>', unsafe_allow_html=True)
    s_col1, s_col2, s_col3 = st.columns([3, 1.2, 1])
    with s_col1:
        search_query = st.text_input(
            "Search policy passages",
            placeholder="Query e.g. minimum attendance requirement or library borrowing limit...",
            key="knowledge_search_input",
        )
    with s_col2:
        domain_filter = st.selectbox(
            "Domain",
            options=["All domains", "attendance", "examinations", "fees", "library", "general"],
            key="knowledge_domain_filter",
        )
    with s_col3:
        st.markdown("<div style='height:1.7rem;'></div>", unsafe_allow_html=True)
        run_search = st.button("Search vectors", key="knowledge_run_search", type="primary", use_container_width=True)

    if run_search:
        if len((search_query or "").strip()) < 3:
            st.warning("Enter at least 3 characters to search.")
        else:
            with st.spinner("Searching pgvector chunks..."):
                hits, s_err = search_documents(
                    query=search_query.strip(),
                    policy_domain=None if domain_filter == "All domains" else domain_filter,
                    top_k=5,
                )
            if s_err:
                st.error(s_err)
            else:
                render_rag_passages(hits)

    st.markdown('<div class="ch-section-title">Indexed Policy Documents</div>', unsafe_allow_html=True)
    if not docs:
        render_empty_state(
            "No policy documents indexed yet",
            "A staff or admin user can upload Markdown or PDF policy circulars above to enable grounded RAG retrieval.",
        )
        return

    for doc in docs:
        status_val = doc.get("approval_status", "active")
        status_badge = badge_html(
            status_val,
            "green" if status_val == "active" else ("amber" if status_val == "draft" else "neutral"),
        )
        domain_badge = badge_html(doc.get("policy_domain", "general"), "blue")
        chunks_badge = badge_html(f"{doc.get('chunk_count', 0)} chunks", "neutral")

        st.markdown(
            f"""
            <div class="ch-card" style="padding:0.9rem 1.1rem;margin-bottom:0.5rem;">
                <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.75rem;flex-wrap:wrap;">
                    <div>
                        <div style="font-size:0.94rem;font-weight:600;color:#E6E6E6;">{esc(doc.get("title"))}</div>
                        <div class="ch-mono" style="font-size:0.74rem;color:#777777;margin-top:0.15rem;">
                            {esc(doc.get("source_filename"))} · {esc(doc.get("doc_type", "markdown"))} · Indexed {esc(format_timestamp(doc.get("created_at")))}
                        </div>
                    </div>
                    <div style="display:flex;flex-wrap:wrap;gap:0.35rem;">
                        {status_badge}
                        {domain_badge}
                        {chunks_badge}
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
