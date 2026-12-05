"""Unit tests for independent RAG parsing, chunking, lexical scoring, conflict signals, and eval metrics."""

from __future__ import annotations

from backend.rag.chunker import chunk_sections
from backend.rag.evaluator import citation_accuracy, precision_at_k, recall_at_k
from backend.rag.parser import clean_text, parse_markdown, parse_pdf
from backend.rag.retriever import RetrievedEvidence, detect_chunk_conflict_signals, lexical_overlap_score
from tests.fixtures.synthetic_policies import (
    ATTENDANCE_ACTIVE_MD,
    ATTENDANCE_DRAFT_CONFLICT_MD,
    build_minimal_pdf_bytes,
)


def test_clean_text_and_parse_markdown_extracts_title_dates_and_sections() -> None:
    cleaned = clean_text("Hello\x00   world\r\n\r\n\r\nLine two")
    assert "\x00" not in cleaned
    assert "\r" not in cleaned

    parsed = parse_markdown(ATTENDANCE_ACTIVE_MD)
    assert parsed.doc_type == "markdown"
    assert "REG-ATT-2026-01" in parsed.title
    assert parsed.effective_date == "01 August 2026"
    assert len(parsed.sections) == 3
    assert parsed.sections[1].heading == "Minimum Attendance Threshold"


def test_parse_pdf_extracts_text_and_page_numbers() -> None:
    pdf_bytes = build_minimal_pdf_bytes("Library borrowing limit is 4 books for 14 days.")
    parsed = parse_pdf(pdf_bytes, fallback_title="Library PDF")
    assert parsed.doc_type == "pdf"
    assert len(parsed.sections) == 1
    assert parsed.sections[0].page_number == 1
    assert "4 books" in parsed.sections[0].text


def test_chunk_sections_respects_overlap_and_bounds() -> None:
    parsed = parse_markdown(ATTENDANCE_ACTIVE_MD)
    chunks = chunk_sections(parsed.sections, max_words=20, overlap_words=5)
    assert len(chunks) >= 2
    assert all(c.token_count <= 26 for c in chunks)
    assert all(c.section_heading for c in chunks)


def test_conflict_signal_detection_flags_active_vs_draft_and_thresholds() -> None:
    active = parse_markdown(ATTENDANCE_ACTIVE_MD)
    draft = parse_markdown(ATTENDANCE_DRAFT_CONFLICT_MD)
    ev1 = RetrievedEvidence(
        chunk_id="c1",
        document_id="d1",
        source_filename="attendance_active.md",
        document_title=active.title,
        policy_domain="attendance",
        approval_status="active",
        section_heading=active.sections[1].heading,
        page_number=None,
        content=active.sections[1].text,
        relevance_score=0.82,
        vector_score=0.80,
        lexical_score=0.88,
    )
    ev2 = RetrievedEvidence(
        chunk_id="c2",
        document_id="d2",
        source_filename="attendance_draft.md",
        document_title=draft.title,
        policy_domain="attendance",
        approval_status="draft",
        section_heading=draft.sections[1].heading,
        page_number=None,
        content=draft.sections[1].text,
        relevance_score=0.71,
        vector_score=0.70,
        lexical_score=0.75,
    )
    signals = detect_chunk_conflict_signals([ev1, ev2])
    assert len(signals) >= 2
    assert any("active and unapproved draft" in s for s in signals)
    assert any("75" in s and "82" in s for s in signals)


def test_lexical_overlap_and_rag_evaluator_metrics() -> None:
    score = lexical_overlap_score("minimum attendance required", "Students must maintain 75% minimum attendance.")
    assert score > 0.5
    assert precision_at_k(["a.md", "b.md", "c.md"], {"a.md", "c.md"}, k=2) == 0.5
    assert recall_at_k(["a.md", "b.md", "c.md"], {"a.md", "c.md"}, k=3) == 1.0
    assert citation_accuracy(["a.md", "x.md"], {"a.md", "b.md"}) == 0.5
