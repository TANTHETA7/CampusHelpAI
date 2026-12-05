"""Independent Markdown and PDF document parsing and cleaning."""

from __future__ import annotations

import hashlib
import io
import re
from dataclasses import dataclass
from typing import Literal

from pypdf import PdfReader


@dataclass(slots=True)
class ParsedSection:
    heading: str
    page_number: int | None
    text: str


@dataclass(slots=True)
class ParsedDocument:
    title: str
    doc_type: Literal["markdown", "pdf"]
    checksum_sha256: str
    effective_date: str | None
    sections: list[ParsedSection]


_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_EFFECTIVE_DATE_RE = re.compile(r"(?:effective\s+date|issue\s+date)\s*[:\-]\s*([^\n\r]+)", re.IGNORECASE)
_MD_HEADING_RE = re.compile(r"^(#{1,3})\s+(.+?)\s*$")


def clean_text(raw: str) -> str:
    """Normalize line endings, remove control bytes, and collapse excessive blank lines."""
    normalized = raw.replace("\r\n", "\n").replace("\r", "\n")
    normalized = _CONTROL_CHARS_RE.sub("", normalized)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in normalized.split("\n")]
    compact = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", compact).strip()


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_markdown(text: str, *, fallback_title: str = "Policy Document") -> ParsedDocument:
    """Parse Markdown text into structured heading-tagged sections."""
    cleaned = clean_text(text)
    checksum = compute_sha256(cleaned.encode("utf-8"))

    title = fallback_title
    effective_match = _EFFECTIVE_DATE_RE.search(cleaned)
    effective_date = effective_match.group(1).strip(" *`") if effective_match else None

    sections: list[ParsedSection] = []
    current_heading = "Overview"
    buffer: list[str] = []

    for line in cleaned.split("\n"):
        heading_match = _MD_HEADING_RE.match(line)
        if heading_match:
            level = len(heading_match.group(1))
            heading_text = heading_match.group(2).strip()
            if level == 1 and title == fallback_title:
                title = heading_text
            if buffer:
                body = "\n".join(buffer).strip()
                if len(body) >= 15:
                    sections.append(ParsedSection(heading=current_heading, page_number=None, text=body))
                buffer.clear()
            current_heading = heading_text
        else:
            buffer.append(line)

    if buffer:
        body = "\n".join(buffer).strip()
        if len(body) >= 15:
            sections.append(ParsedSection(heading=current_heading, page_number=None, text=body))

    if not sections and cleaned:
        sections.append(ParsedSection(heading=current_heading, page_number=None, text=cleaned))

    return ParsedDocument(
        title=title,
        doc_type="markdown",
        checksum_sha256=checksum,
        effective_date=effective_date,
        sections=sections,
    )


def parse_pdf(pdf_bytes: bytes, *, fallback_title: str = "Policy Document") -> ParsedDocument:
    """Extract and clean page-by-page sections from PDF bytes."""
    checksum = compute_sha256(pdf_bytes)
    reader = PdfReader(io.BytesIO(pdf_bytes))

    sections: list[ParsedSection] = []
    detected_title = fallback_title
    effective_date: str | None = None

    for idx, page in enumerate(reader.pages, start=1):
        raw_page = page.extract_text() or ""
        cleaned = clean_text(raw_page)
        if not cleaned:
            continue
        if idx == 1:
            first_line = cleaned.splitlines()[0].strip()
            if 3 <= len(first_line) <= 140:
                detected_title = first_line
        if effective_date is None:
            eff = _EFFECTIVE_DATE_RE.search(cleaned)
            if eff:
                effective_date = eff.group(1).strip(" *`")

        sections.append(
            ParsedSection(
                heading=f"Page {idx}",
                page_number=idx,
                text=cleaned,
            )
        )

    if not sections:
        raise ValueError("PDF contains no extractable text.")

    return ParsedDocument(
        title=detected_title,
        doc_type="pdf",
        checksum_sha256=checksum,
        effective_date=effective_date,
        sections=sections,
    )
