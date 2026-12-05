"""Staff human-approval workflow, duplicate-decision guard, and IMAP verification service."""

from __future__ import annotations

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.core.config import Settings
from backend.models.entities import User
from backend.repositories.enquiry_repo import EnquiryRepository
from backend.schemas.api import (
    EmailDeliveryResponse,
    EnquiryResponse,
    ReviewDecisionRequest,
    ReviewQueueResponse,
)
from backend.services.email_service import EmailService
from backend.services.enquiry_service import serialize_enquiry


class ReviewService:
    """Manages staff review queues, approval/rejection decisions, and email verification."""

    def __init__(self, db: Session, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self.repo = EnquiryRepository(db)
        self.email_service = EmailService(settings)

    def get_queue(self, *, user: User) -> ReviewQueueResponse:
        all_items = self.repo.list_enquiries(organization_id=user.organization_id, limit=500)
        pending = [e for e in all_items if e.status not in {"approved", "rejected"}]
        approved = [e for e in all_items if e.status == "approved"]
        rejected = [e for e in all_items if e.status == "rejected"]
        return ReviewQueueResponse(
            pending_count=len(pending),
            approved_count=len(approved),
            rejected_count=len(rejected),
            total_count=len(all_items),
            items=[serialize_enquiry(e) for e in all_items],
        )

    def decide(
        self,
        *,
        user: User,
        enquiry_id: UUID,
        req: ReviewDecisionRequest,
        ip_address: str,
    ) -> EnquiryResponse:
        enquiry = self.repo.get_enquiry(
            organization_id=user.organization_id,
            enquiry_id=enquiry_id,
        )
        if enquiry is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enquiry not found.")

        if enquiry.review_decision is not None or enquiry.status in {"approved", "rejected"}:
            if req.idempotency_key and enquiry.review_decision and enquiry.review_decision.idempotency_key == req.idempotency_key:
                return serialize_enquiry(enquiry)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This enquiry already has a finalized staff decision.",
            )

        decision_rec = self.repo.create_review_decision(
            enquiry=enquiry,
            reviewer_id=user.id,
            reviewer_name=user.full_name,
            decision=req.decision,
            reason=req.reason.strip(),
            idempotency_key=req.idempotency_key,
        )

        if req.decision == "approve":
            dispatch_status, detail = self.email_service.send_approved_response(
                enquiry_id=str(enquiry.id),
                recipient_email=enquiry.student_email,
                question=enquiry.question,
                approved_answer=enquiry.ai_answer,
                reviewer_name=user.full_name,
            )
            self.repo.create_email_delivery(
                enquiry_id=enquiry.id,
                organization_id=enquiry.organization_id,
                recipient_email=enquiry.student_email,
                dispatch_status=dispatch_status,
                verification_detail=detail,
            )

        self.repo.append_audit_event(
            organization_id=enquiry.organization_id,
            actor_user_id=user.id,
            actor_role=user.role,
            action="enquiry.approved" if req.decision == "approve" else "enquiry.rejected",
            resource_type="review_decision",
            resource_id=str(decision_rec.id),
            ip_address=ip_address,
            metadata_json={
                "enquiry_id": str(enquiry.id),
                "decision": req.decision,
                "reason": req.reason.strip(),
            },
        )
        self.db.commit()
        self.db.expire(enquiry)

        refreshed = self.repo.get_enquiry(organization_id=user.organization_id, enquiry_id=enquiry_id)
        assert refreshed is not None
        return serialize_enquiry(refreshed)

    def verify_email(
        self,
        *,
        user: User,
        enquiry_id: UUID,
        ip_address: str,
    ) -> EmailDeliveryResponse:
        enquiry = self.repo.get_enquiry(
            organization_id=user.organization_id,
            enquiry_id=enquiry_id,
        )
        if enquiry is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enquiry not found.")

        if enquiry.status != "approved":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email receipt can only be verified for staff-approved enquiries.",
            )

        verified, checked_at, detail = self.email_service.verify_inbox_receipt(enquiry_id=str(enquiry.id))
        prior_dispatch = enquiry.email_deliveries[-1].dispatch_status if enquiry.email_deliveries else "not_configured"
        delivery = self.repo.create_email_delivery(
            enquiry_id=enquiry.id,
            organization_id=enquiry.organization_id,
            recipient_email=enquiry.student_email,
            dispatch_status=prior_dispatch,
            imap_verified=verified,
            imap_checked_at=checked_at,
            verification_detail=detail,
        )
        self.repo.append_audit_event(
            organization_id=enquiry.organization_id,
            actor_user_id=user.id,
            actor_role=user.role,
            action="email.verification_checked",
            resource_type="email_delivery",
            resource_id=str(delivery.id),
            ip_address=ip_address,
            metadata_json={"enquiry_id": str(enquiry.id), "verified": verified},
        )
        self.db.commit()

        return EmailDeliveryResponse(
            id=delivery.id,
            enquiry_id=delivery.enquiry_id,
            recipient_email=delivery.recipient_email,
            dispatch_status=delivery.dispatch_status,
            imap_verified=delivery.imap_verified,
            imap_checked_at=delivery.imap_checked_at,
            verification_detail=delivery.verification_detail,
            created_at=delivery.created_at,
        )
