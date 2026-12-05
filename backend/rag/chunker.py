"""Heading- and page-aware overlapping text chunker."""

from __future__ import annotations

from dataclasses import dataclass

from backend.rag.parser import ParsedSection


@dataclass(slots=True)
class TextChunk:
    chunk_index: int
    section_heading: str
    page_number: int | None
    content: str
    token_count: int
    metadata_json: dict


def chunk_sections(
    sections: list[ParsedSection],
    *,
    max_words: int = 180,
    overlap_words: int = 35,
) -> list[TextChunk]:
    """Split parsed document sections into bounded overlapping chunks."""
    if overlap_words >= max_words:
        raise ValueError("overlap_words must be smaller than max_words")

    chunks: list[TextChunk] = []
    chunk_idx = 0

    for sec in sections:
        words = sec.text.split()
        if not words:
            continue

        if len(words) <= max_words:
            text = f"{sec.heading}: {' '.join(words)}"
            chunks.append(
                TextChunk(
                    chunk_index=chunk_idx,
                    section_heading=sec.heading[:255],
                    page_number=sec.page_number,
                    content=text,
                    token_count=len(text.split()),
                    metadata_json={"section": sec.heading, "page": sec.page_number},
                )
            )
            chunk_idx += 1
            continue

        step = max_words - overlap_words
        start = 0
        while start < len(words):
            window = words[start : start + max_words]
            if not window:
                break
            text = f"{sec.heading}: {' '.join(window)}"
            chunks.append(
                TextChunk(
                    chunk_index=chunk_idx,
                    section_heading=sec.heading[:255],
                    page_number=sec.page_number,
                    content=text,
                    token_count=len(text.split()),
                    metadata_json={"section": sec.heading, "page": sec.page_number},
                )
            )
            chunk_idx += 1
            if start + max_words >= len(words):
                break
            start += step

    return chunks
