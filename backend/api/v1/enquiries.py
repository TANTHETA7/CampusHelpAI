"""Enquiry submission and tenant/student-isolated query routes."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.agents.llm_client import ChatProvider
from backend.api.v1.deps import get_chat_client, get_client_ip, get_current_user, get_embedder
from backend.core.config import Settings, get_settings
from backend.db.session import get_db
from backend.models.entities import User
from backend.rag.embeddings import EmbeddingProvider
from backend.schemas.api import EnquiryCreateRequest, EnquiryResponse
from backend.services.enquiry_service import EnquiryService

router = APIRouter(prefix="/enquiries", tags=["Enquiries"])


@router.post("", response_model=EnquiryResponse, status_code=status.HTTP_201_CREATED)
def submit_enquiry(
    body: EnquiryCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    embedder: EmbeddingProvider = Depends(get_embedder),
    chat_client: ChatProvider = Depends(get_chat_client),
    ip: str = Depends(get_client_ip),
) -> EnquiryResponse:
    return EnquiryService(db, settings, embedder=embedder, chat_client=chat_client).submit_enquiry(
        user=current_user,
        req=body,
        ip_address=ip,
    )


@router.get("", response_model=list[EnquiryResponse])
def list_enquiries(
    status_filter: str | None = Query(default=None, alias="status"),
    category: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    embedder: EmbeddingProvider = Depends(get_embedder),
    chat_client: ChatProvider = Depends(get_chat_client),
) -> list[EnquiryResponse]:
    return EnquiryService(db, settings, embedder=embedder, chat_client=chat_client).list_enquiries(
        user=current_user,
        status_filter=status_filter,
        category=category,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get("/{enquiry_id}", response_model=EnquiryResponse)
def get_enquiry(
    enquiry_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    embedder: EmbeddingProvider = Depends(get_embedder),
    chat_client: ChatProvider = Depends(get_chat_client),
) -> EnquiryResponse:
    return EnquiryService(db, settings, embedder=embedder, chat_client=chat_client).get_enquiry(
        user=current_user,
        enquiry_id=enquiry_id,
    )
