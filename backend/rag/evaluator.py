"""Retrieval and citation evaluation metrics."""

from __future__ import annotations


def precision_at_k(retrieved_sources: list[str], relevant_sources: set[str], k: int) -> float:
    """Compute precision@k over unique source documents retrieved in top-k."""
    if k <= 0 or not retrieved_sources:
        return 0.0
    top = retrieved_sources[:k]
    hits = sum(1 for src in top if src in relevant_sources)
    return round(hits / len(top), 4)


def recall_at_k(retrieved_sources: list[str], relevant_sources: set[str], k: int) -> float:
    """Compute recall@k over ground-truth relevant source documents."""
    if not relevant_sources:
        return 1.0
    top_set = set(retrieved_sources[:k])
    hits = len(top_set & relevant_sources)
    return round(hits / len(relevant_sources), 4)


def citation_accuracy(cited_sources: list[str], retrieved_sources: set[str]) -> float:
    """Fraction of cited sources that exist in the actually retrieved evidence set."""
    if not cited_sources:
        return 0.0
    valid = sum(1 for src in cited_sources if src in retrieved_sources)
    return round(valid / len(cited_sources), 4)
