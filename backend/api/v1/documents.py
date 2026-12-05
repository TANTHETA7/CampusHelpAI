"""Policy document ingestion and vector search routes."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from backend.api.v1.deps import get_client_ip, get_current_user, get_embedder, require_roles
from backend.core.config import Settings, get_settings
from backend.db.session import get_db
from backend.models.entities import User
from backend.rag.embeddings import EmbeddingProvider
from backend.schemas.api import (
    DocumentIngestRequest,
    DocumentSearchRequest,
    PolicyDocumentResponse,
    RetrievedChunkResponse,
)
from backend.services.document_service import DocumentService

router = APIRouter(prefix="/documents", tags=["Knowledge & RAG"])

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


@router.post("", response_model=PolicyDocumentResponse, status_code=status.HTTP_201_CREATED)
def ingest_markdown_document(
    body: DocumentIngestRequest,
    current_user: User = Depends(require_roles("staff", "admin")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    embedder: EmbeddingProvider = Depends(get_embedder),
    ip: str = Depends(get_client_ip),
) -> PolicyDocumentResponse:
    return DocumentService(db, settings, embedder).ingest_markdown(
        user=current_user,
        req=body,
        ip_address=ip,
    )


@router.post("/upload", response_model=PolicyDocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_policy_file(
    file: UploadFile = File(...),
    title: str = Form(...),
    policy_domain: str = Form("general"),
    effective_date: str | None = Form(None),
    approval_status: str = Form("active"),
    current_user: User = Depends(require_roles("staff", "admin")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    embedder: EmbeddingProvider = Depends(get_embedder),
    ip: str = Depends(get_client_ip),
) -> PolicyDocumentResponse:
    filename = (file.filename or "").strip()
    lower = filename.lower()
    if not (lower.endswith(".md") or lower.endswith(".txt") or lower.endswith(".pdf")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .md, .txt, and .pdf files are supported.",
        )
    if approval_status not in {"active", "draft", "archived"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid approval_status.")

    raw = await file.read()
    if not raw or len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must be non-empty and at most 10 MB.",
        )

    svc = DocumentService(db, settings, embedder)
    if lower.endswith(".pdf"):
        return svc.ingest_pdf(
            user=current_user,
            title=title,
            source_filename=filename,
            pdf_bytes=raw,
            policy_domain=policy_domain,
            effective_date=effective_date,
            approval_status=approval_status,
            ip_address=ip,
        )

    req = DocumentIngestRequest(
        title=title,
        source_filename=filename,
        content=raw.decode("utf-8", errors="replace"),
        policy_domain=policy_domain,
        effective_date=effective_date,
        approval_status=approval_status,  # type: ignore[arg-type]
    )
    return svc.ingest_markdown(user=current_user, req=req, ip_address=ip)


@router.get("", response_model=list[PolicyDocumentResponse])
def list_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    embedder: EmbeddingProvider = Depends(get_embedder),
) -> list[PolicyDocumentResponse]:
    return DocumentService(db, settings, embedder).list_documents(organization_id=current_user.organization_id)


@router.get("/{document_id}", response_model=PolicyDocumentResponse)
def get_document(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    embedder: EmbeddingProvider = Depends(get_embedder),
) -> PolicyDocumentResponse:
    return DocumentService(db, settings, embedder).get_document(
        organization_id=current_user.organization_id,
        document_id=document_id,
    )


@router.post("/search", response_model=list[RetrievedChunkResponse])
def search_documents(
    body: DocumentSearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    embedder: EmbeddingProvider = Depends(get_embedder),
) -> list[RetrievedChunkResponse]:
    return DocumentService(db, settings, embedder).search(
        organization_id=current_user.organization_id,
        req=body,
    )
