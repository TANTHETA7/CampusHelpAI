"""Repository operations for policy documents and pgvector chunks."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.models.entities import DocumentChunk, PolicyDocument


class DocumentRepository:
    """Tenant-scoped persistence and pgvector similarity search for policy chunks."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_checksum(self, *, organization_id: UUID, checksum_sha256: str) -> PolicyDocument | None:
        return self.db.scalar(
            select(PolicyDocument).where(
                PolicyDocument.organization_id == organization_id,
                PolicyDocument.checksum_sha256 == checksum_sha256,
            )
        )

    def get_document(self, *, organization_id: UUID, document_id: UUID) -> PolicyDocument | None:
        return self.db.scalar(
            select(PolicyDocument).where(
                PolicyDocument.organization_id == organization_id,
                PolicyDocument.id == document_id,
            )
        )

    def list_documents_with_counts(self, *, organization_id: UUID) -> list[tuple[PolicyDocument, int]]:
        stmt = (
            select(PolicyDocument, func.count(DocumentChunk.id))
            .outerjoin(DocumentChunk, DocumentChunk.document_id == PolicyDocument.id)
            .where(PolicyDocument.organization_id == organization_id)
            .group_by(PolicyDocument.id)
            .order_by(PolicyDocument.created_at.desc())
        )
        return list(self.db.execute(stmt).all())

    def create_document_with_chunks(
        self,
        *,
        organization_id: UUID,
        title: str,
        source_filename: str,
        doc_type: str,
        policy_domain: str,
        effective_date: str | None,
        approval_status: str,
        checksum_sha256: str,
        created_by: UUID | None,
        chunks: list[dict],
    ) -> tuple[PolicyDocument, int]:
        doc = PolicyDocument(
            organization_id=organization_id,
            title=title,
            source_filename=source_filename,
            doc_type=doc_type,
            policy_domain=policy_domain,
            effective_date=effective_date,
            approval_status=approval_status,
            checksum_sha256=checksum_sha256,
            created_by=created_by,
        )
        self.db.add(doc)
        self.db.flush()

        for item in chunks:
            chunk = DocumentChunk(
                organization_id=organization_id,
                document_id=doc.id,
                chunk_index=item["chunk_index"],
                section_heading=item["section_heading"],
                page_number=item.get("page_number"),
                content=item["content"],
                token_count=item["token_count"],
                embedding=item["embedding"],
                metadata_json=item.get("metadata_json", {}),
            )
            self.db.add(chunk)
        self.db.flush()
        return doc, len(chunks)

    def vector_search(
        self,
        *,
        organization_id: UUID,
        query_embedding: list[float],
        limit: int = 20,
        policy_domain: str | None = None,
        approval_status: str | None = None,
    ) -> list[tuple[DocumentChunk, PolicyDocument, float]]:
        """Execute parameterized pgvector cosine similarity search scoped by organization."""
        distance_expr = DocumentChunk.embedding.cosine_distance(query_embedding)
        similarity_expr = (1.0 - distance_expr).label("vector_score")

        stmt = (
            select(DocumentChunk, PolicyDocument, similarity_expr)
            .join(PolicyDocument, PolicyDocument.id == DocumentChunk.document_id)
            .where(DocumentChunk.organization_id == organization_id)
        )
        if policy_domain:
            stmt = stmt.where(PolicyDocument.policy_domain == policy_domain)
        if approval_status:
            stmt = stmt.where(PolicyDocument.approval_status == approval_status)
        else:
            stmt = stmt.where(PolicyDocument.approval_status != "archived")

        stmt = stmt.order_by(distance_expr.asc()).limit(limit)
        rows = self.db.execute(stmt).all()
        return [(chunk, doc, max(0.0, float(score))) for chunk, doc, score in rows]
