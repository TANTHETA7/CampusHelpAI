"""Policy document ingestion and vector search service."""

from __future__ import annotations

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.core.config import Settings
from backend.models.entities import User
from backend.rag.chunker import chunk_sections
from backend.rag.embeddings import EmbeddingError, EmbeddingProvider
from backend.rag.parser import parse_markdown, parse_pdf
from backend.rag.retriever import HybridRetriever
from backend.repositories.document_repo import DocumentRepository
from backend.repositories.enquiry_repo import EnquiryRepository
from backend.schemas.api import (
    DocumentIngestRequest,
    DocumentSearchRequest,
    PolicyDocumentResponse,
    RetrievedChunkResponse,
)


class DocumentService:
    """Handles Markdown/PDF document ingestion, embedding, and tenant-scoped search."""

    def __init__(self, db: Session, settings: Settings, embedder: EmbeddingProvider) -> None:
        self.db = db
        self.settings = settings
        self.embedder = embedder
        self.doc_repo = DocumentRepository(db)
        self.audit_repo = EnquiryRepository(db)

    def ingest_markdown(
        self,
        *,
        user: User,
        req: DocumentIngestRequest,
        ip_address: str,
    ) -> PolicyDocumentResponse:
        parsed = parse_markdown(req.content, fallback_title=req.title)
        return self._persist_parsed(
            user=user,
            title=req.title,
            source_filename=req.source_filename,
            policy_domain=req.policy_domain,
            effective_date=req.effective_date or parsed.effective_date,
            approval_status=req.approval_status,
            parsed=parsed,
            ip_address=ip_address,
        )

    def ingest_pdf(
        self,
        *,
        user: User,
        title: str,
        source_filename: str,
        pdf_bytes: bytes,
        policy_domain: str,
        effective_date: str | None,
        approval_status: str,
        ip_address: str,
    ) -> PolicyDocumentResponse:
        try:
            parsed = parse_pdf(pdf_bytes, fallback_title=title)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        return self._persist_parsed(
            user=user,
            title=title or parsed.title,
            source_filename=source_filename,
            policy_domain=policy_domain,
            effective_date=effective_date or parsed.effective_date,
            approval_status=approval_status,
            parsed=parsed,
            ip_address=ip_address,
        )

    def _persist_parsed(
        self,
        *,
        user: User,
        title: str,
        source_filename: str,
        policy_domain: str,
        effective_date: str | None,
        approval_status: str,
        parsed,
        ip_address: str,
    ) -> PolicyDocumentResponse:
        existing = self.doc_repo.get_by_checksum(
            organization_id=user.organization_id,
            checksum_sha256=parsed.checksum_sha256,
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Document with identical content already exists ({existing.source_filename}).",
            )

        chunks = chunk_sections(parsed.sections)
        if not chunks:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No indexable text chunks found.")

        try:
            vectors = self.embedder.embed_batch([c.content for c in chunks])
        except EmbeddingError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Embedding generation failed: {exc}",
            ) from exc

        chunk_dicts = [
            {
                "chunk_index": c.chunk_index,
                "section_heading": c.section_heading,
                "page_number": c.page_number,
                "content": c.content,
                "token_count": c.token_count,
                "embedding": vec,
                "metadata_json": c.metadata_json,
            }
            for c, vec in zip(chunks, vectors, strict=True)
        ]

        doc, chunk_count = self.doc_repo.create_document_with_chunks(
            organization_id=user.organization_id,
            title=title,
            source_filename=source_filename,
            doc_type=parsed.doc_type,
            policy_domain=policy_domain,
            effective_date=effective_date,
            approval_status=approval_status,
            checksum_sha256=parsed.checksum_sha256,
            created_by=user.id,
            chunks=chunk_dicts,
        )
        self.audit_repo.append_audit_event(
            organization_id=user.organization_id,
            actor_user_id=user.id,
            actor_role=user.role,
            action="document.ingested",
            resource_type="policy_document",
            resource_id=str(doc.id),
            ip_address=ip_address,
            metadata_json={"source_filename": source_filename, "chunk_count": chunk_count},
        )
        self.db.commit()

        return PolicyDocumentResponse(
            id=doc.id,
            organization_id=doc.organization_id,
            title=doc.title,
            source_filename=doc.source_filename,
            doc_type=doc.doc_type,  # type: ignore[arg-type]
            policy_domain=doc.policy_domain,
            effective_date=doc.effective_date,
            approval_status=doc.approval_status,  # type: ignore[arg-type]
            chunk_count=chunk_count,
            created_at=doc.created_at,
        )

    def list_documents(self, *, organization_id: UUID) -> list[PolicyDocumentResponse]:
        rows = self.doc_repo.list_documents_with_counts(organization_id=organization_id)
        return [
            PolicyDocumentResponse(
                id=doc.id,
                organization_id=doc.organization_id,
                title=doc.title,
                source_filename=doc.source_filename,
                doc_type=doc.doc_type,  # type: ignore[arg-type]
                policy_domain=doc.policy_domain,
                effective_date=doc.effective_date,
                approval_status=doc.approval_status,  # type: ignore[arg-type]
                chunk_count=int(cnt),
                created_at=doc.created_at,
            )
            for doc, cnt in rows
        ]

    def get_document(self, *, organization_id: UUID, document_id: UUID) -> PolicyDocumentResponse:
        rows = self.doc_repo.list_documents_with_counts(organization_id=organization_id)
        for doc, cnt in rows:
            if doc.id == document_id:
                return PolicyDocumentResponse(
                    id=doc.id,
                    organization_id=doc.organization_id,
                    title=doc.title,
                    source_filename=doc.source_filename,
                    doc_type=doc.doc_type,  # type: ignore[arg-type]
                    policy_domain=doc.policy_domain,
                    effective_date=doc.effective_date,
                    approval_status=doc.approval_status,  # type: ignore[arg-type]
                    chunk_count=int(cnt),
                    created_at=doc.created_at,
                )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy document not found.")

    def search(self, *, organization_id: UUID, req: DocumentSearchRequest) -> list[RetrievedChunkResponse]:
        retriever = HybridRetriever(
            doc_repo=self.doc_repo,
            embedder=self.embedder,
            min_evidence_score=self.settings.MIN_EVIDENCE_SCORE,
        )
        try:
            outcome = retriever.retrieve(
                organization_id=organization_id,
                query=req.query,
                top_k=req.top_k,
                policy_domain=req.policy_domain,
                approval_status=req.approval_status,
            )
        except EmbeddingError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Search embedding failed: {exc}",
            ) from exc

        return [RetrievedChunkResponse(**c.to_dict()) for c in outcome.chunks]
