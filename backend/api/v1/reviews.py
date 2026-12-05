"""Staff human-approval review queue, decision, and email verification routes."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.api.v1.deps import get_client_ip, require_roles
from backend.core.config import Settings, get_settings
from backend.db.session import get_db
from backend.models.entities import User
from backend.schemas.api import (
    EmailDeliveryResponse,
    EnquiryResponse,
    ReviewDecisionRequest,
    ReviewQueueResponse,
)
from backend.services.review_service import ReviewService

router = APIRouter(prefix="/reviews", tags=["Human Review"])


@router.get("/queue", response_model=ReviewQueueResponse)
def get_review_queue(
    staff_user: User = Depends(require_roles("staff", "admin")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ReviewQueueResponse:
    return ReviewService(db, settings).get_queue(user=staff_user)


@router.post("/{enquiry_id}/decision", response_model=EnquiryResponse)
def submit_review_decision(
    enquiry_id: UUID,
    body: ReviewDecisionRequest,
    staff_user: User = Depends(require_roles("staff", "admin")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    ip: str = Depends(get_client_ip),
) -> EnquiryResponse:
    return ReviewService(db, settings).decide(
        user=staff_user,
        enquiry_id=enquiry_id,
        req=body,
        ip_address=ip,
    )


@router.post("/{enquiry_id}/verify-email", response_model=EmailDeliveryResponse)
def verify_enquiry_email(
    enquiry_id: UUID,
    staff_user: User = Depends(require_roles("staff", "admin")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    ip: str = Depends(get_client_ip),
) -> EmailDeliveryResponse:
    return ReviewService(db, settings).verify_email(
        user=staff_user,
        enquiry_id=enquiry_id,
        ip_address=ip,
    )
