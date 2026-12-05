"""Hybrid pgvector + lexical retrieval, metadata filtering, citations, and conflict signals."""

from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import UUID

from backend.rag.embeddings import EmbeddingProvider
from backend.repositories.document_repo import DocumentRepository

_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "to", "of", "in", "for",
    "on", "and", "or", "with", "what", "which", "how", "many", "can", "do", "does",
    "must", "should", "i", "my", "we", "our", "at", "by", "from", "if", "it",
}
_WORD_RE = re.compile(r"[a-z0-9]+%?")
_PERCENT_RE = re.compile(r"\b(\d{1,3})%")


@dataclass(slots=True)
class RetrievedEvidence:
    chunk_id: str
    document_id: str
    source_filename: str
    document_title: str
    policy_domain: str
    approval_status: str
    section_heading: str
    page_number: int | None
    content: str
    relevance_score: float
    vector_score: float
    lexical_score: float

    def to_dict(self) -> dict:
        return {
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "source_filename": self.source_filename,
            "document_title": self.document_title,
            "policy_domain": self.policy_domain,
            "approval_status": self.approval_status,
            "section_heading": self.section_heading,
            "page_number": self.page_number,
            "content": self.content,
            "relevance_score": self.relevance_score,
            "vector_score": self.vector_score,
            "lexical_score": self.lexical_score,
        }

    def to_citation(self) -> dict:
        ref = f"Page {self.page_number}" if self.page_number else self.section_heading
        return {
            "document_id": self.document_id,
            "source": self.source_filename,
            "title": self.document_title,
            "reference": ref,
            "approval_status": self.approval_status,
            "relevance_score": self.relevance_score,
        }


@dataclass(slots=True)
class RetrievalOutcome:
    chunks: list[RetrievedEvidence]
    missing_evidence: bool
    conflict_signals: list[str]
    max_score: float


def _keywords(text: str) -> set[str]:
    return {t for t in _WORD_RE.findall(text.lower()) if t not in _STOPWORDS and len(t) > 1}


def lexical_overlap_score(query: str, content: str) -> float:
    q_terms = _keywords(query)
    if not q_terms:
        return 0.0
    c_terms = _keywords(content)
    if not c_terms:
        return 0.0
    return round(len(q_terms & c_terms) / len(q_terms), 4)


def detect_chunk_conflict_signals(chunks: list[RetrievedEvidence]) -> list[str]:
    """Detect deterministic policy conflict indicators across retrieved chunks."""
    if len(chunks) < 2:
        return []

    signals: list[str] = []
    statuses_by_domain: dict[str, set[str]] = {}
    percentages_by_doc: dict[str, set[str]] = {}

    for ch in chunks:
        statuses_by_domain.setdefault(ch.policy_domain, set()).add(ch.approval_status)
        pcts = set(_PERCENT_RE.findall(ch.content))
        if pcts:
            percentages_by_doc.setdefault(ch.source_filename, set()).update(pcts)

    for domain, statuses in statuses_by_domain.items():
        if "active" in statuses and "draft" in statuses:
            signals.append(
                f"Both active and unapproved draft documents were retrieved in domain '{domain}'."
            )

    if len(percentages_by_doc) >= 2:
        distinct_sets = {frozenset(v) for v in percentages_by_doc.values()}
        if len(distinct_sets) >= 2:
            summary = ", ".join(f"{src}: {sorted(vals)}%" for src, vals in sorted(percentages_by_doc.items()))
            signals.append(f"Retrieved policy sources specify differing percentage thresholds ({summary}).")

    return signals


class HybridRetriever:
    """Combines pgvector cosine similarity with lexical keyword overlap and metadata filters."""

    def __init__(
        self,
        *,
        doc_repo: DocumentRepository,
        embedder: EmbeddingProvider,
        min_evidence_score: float = 0.35,
    ) -> None:
        self.doc_repo = doc_repo
        self.embedder = embedder
        self.min_evidence_score = min_evidence_score

    def retrieve(
        self,
        *,
        organization_id: UUID,
        query: str,
        top_k: int = 5,
        policy_domain: str | None = None,
        approval_status: str | None = None,
    ) -> RetrievalOutcome:
        query_vec = self.embedder.embed_text(query)
        raw_hits = self.doc_repo.vector_search(
            organization_id=organization_id,
            query_embedding=query_vec,
            limit=max(top_k * 3, 15),
            policy_domain=policy_domain,
            approval_status=approval_status,
        )

        # Fallback: if strict domain filter yielded no chunks, retry across all domains in same org
        if not raw_hits and policy_domain is not None:
            raw_hits = self.doc_repo.vector_search(
                organization_id=organization_id,
                query_embedding=query_vec,
                limit=max(top_k * 3, 15),
                policy_domain=None,
                approval_status=approval_status,
            )

        scored: list[RetrievedEvidence] = []
        for chunk, doc, vec_score in raw_hits:
            lex_score = lexical_overlap_score(query, chunk.content)
            combined = round(0.75 * vec_score + 0.25 * lex_score, 4)
            scored.append(
                RetrievedEvidence(
                    chunk_id=str(chunk.id),
                    document_id=str(doc.id),
                    source_filename=doc.source_filename,
                    document_title=doc.title,
                    policy_domain=doc.policy_domain,
                    approval_status=doc.approval_status,
                    section_heading=chunk.section_heading,
                    page_number=chunk.page_number,
                    content=chunk.content,
                    relevance_score=combined,
                    vector_score=round(vec_score, 4),
                    lexical_score=lex_score,
                )
            )

        scored.sort(key=lambda item: item.relevance_score, reverse=True)
        top_chunks = scored[:top_k]
        max_score = top_chunks[0].relevance_score if top_chunks else 0.0
        missing = not top_chunks or max_score < self.min_evidence_score
        signals = detect_chunk_conflict_signals(top_chunks)

        return RetrievalOutcome(
            chunks=top_chunks,
            missing_evidence=missing,
            conflict_signals=signals,
            max_score=max_score,
        )
