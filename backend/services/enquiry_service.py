"""Enquiry submission, multi-agent orchestration, and tenant-scoped query services."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.agents.llm_client import ChatProvider
from backend.agents.orchestrator import HelpdeskOrchestrator
from backend.core.config import Settings
from backend.models.entities import Enquiry, User
from backend.rag.embeddings import EmbeddingProvider
from backend.rag.retriever import HybridRetriever
from backend.repositories.document_repo import DocumentRepository
from backend.repositories.enquiry_repo import EnquiryRepository
from backend.schemas.api import (
    AgentStepTraceResponse,
    EmailDeliveryResponse,
    EnquiryCreateRequest,
    EnquiryResponse,
    ReviewDecisionResponse,
)


def serialize_enquiry(enquiry: Enquiry) -> EnquiryResponse:
    """Convert ORM Enquiry into API response, explicitly distinguishing AI drafts from staff decisions."""
    decision_resp = None
    if enquiry.review_decision is not None:
        rd = enquiry.review_decision
        decision_resp = ReviewDecisionResponse(
            id=rd.id,
            enquiry_id=rd.enquiry_id,
            reviewer_id=rd.reviewer_id,
            reviewer_name=rd.reviewer_name,
            decision=rd.decision,  # type: ignore[arg-type]
            reason=rd.reason,
            decided_at=rd.decided_at,
        )

    latest_email = None
    if enquiry.email_deliveries:
        latest = sorted(enquiry.email_deliveries, key=lambda d: d.created_at)[-1]
        latest_email = EmailDeliveryResponse(
            id=latest.id,
            enquiry_id=latest.enquiry_id,
            recipient_email=latest.recipient_email,
            dispatch_status=latest.dispatch_status,
            imap_verified=latest.imap_verified,
            imap_checked_at=latest.imap_checked_at,
            verification_detail=latest.verification_detail,
            created_at=latest.created_at,
        )

    steps: list[AgentStepTraceResponse] = []
    if enquiry.agent_runs:
        latest_run = sorted(enquiry.agent_runs, key=lambda r: r.started_at)[-1]
        steps = [
            AgentStepTraceResponse(
                step_index=m.step_index,
                agent_name=m.agent_name,
                status=m.status,
                attempt_count=m.attempt_count,
                latency_ms=m.latency_ms,
                error_detail=m.error_detail,
                output_payload=m.output_payload,
            )
            for m in latest_run.messages
        ]

    is_official = enquiry.status == "approved" and decision_resp is not None and decision_resp.decision == "approve"

    return EnquiryResponse(
        id=enquiry.id,
        organization_id=enquiry.organization_id,
        student_id=enquiry.student_id,
        student_email=enquiry.student_email,
        question=enquiry.question,
        category=enquiry.category,
        status=enquiry.status,
        official_decision=is_official,
        ai_answer=enquiry.ai_answer,
        confidence_score=enquiry.confidence_score,
        evidence_status=enquiry.evidence_status,
        conflict_detected=enquiry.conflict_detected,
        missing_evidence=enquiry.missing_evidence,
        requires_human_review=enquiry.requires_human_review,
        escalation_reason=enquiry.escalation_reason,
        citations=enquiry.citations_json,
        retrieved_chunks=enquiry.retrieved_chunks_json,
        specialist_summary=enquiry.specialist_summary_json,
        review_decision=decision_resp,
        latest_email_delivery=latest_email,
        agent_steps=steps,
        created_at=enquiry.created_at,
        updated_at=enquiry.updated_at,
    )


class EnquiryService:
    """Orchestrates enquiry creation and enforces strict student/tenant access isolation."""

    def __init__(
        self,
        db: Session,
        settings: Settings,
        *,
        embedder: EmbeddingProvider,
        chat_client: ChatProvider | None,
    ) -> None:
        self.db = db
        self.settings = settings
        self.embedder = embedder
        self.chat_client = chat_client
        self.enquiry_repo = EnquiryRepository(db)
        self.doc_repo = DocumentRepository(db)

    def submit_enquiry(
        self,
        *,
        user: User,
        req: EnquiryCreateRequest,
        ip_address: str,
    ) -> EnquiryResponse:
        if req.idempotency_key:
            existing = self.enquiry_repo.get_by_idempotency_key(
                organization_id=user.organization_id,
                student_id=user.id,
                idempotency_key=req.idempotency_key,
            )
            if existing is not None:
                return serialize_enquiry(existing)

        started_at = datetime.now(timezone.utc)
        retriever = HybridRetriever(
            doc_repo=self.doc_repo,
            embedder=self.embedder,
            min_evidence_score=self.settings.MIN_EVIDENCE_SCORE,
        )
        orchestrator = HelpdeskOrchestrator(
            retriever=retriever,
            chat_client=self.chat_client,
            confidence_threshold=self.settings.AUTO_APPROVE_CONFIDENCE_THRESHOLD,
        )
        outcome = orchestrator.run(organization_id=user.organization_id, question=req.question.strip())
        completed_at = datetime.now(timezone.utc)

        specialist_summary = {
            "classification": outcome.classification.model_dump(mode="json"),
            "verification": outcome.verification.model_dump(mode="json"),
            "conflict_analysis": outcome.conflict_analysis.model_dump(mode="json"),
            "review_gate": outcome.review_gate.model_dump(mode="json"),
            "orchestration_status": outcome.orchestration_status,
            "total_latency_ms": outcome.total_latency_ms,
        }

        enquiry = self.enquiry_repo.create_enquiry(
            organization_id=user.organization_id,
            student_id=user.id,
            student_email=str(req.student_email or user.email),
            question=req.question.strip(),
            idempotency_key=req.idempotency_key,
            category=outcome.classification.domain,
            status=outcome.review_gate.status,
            ai_answer=outcome.draft.answer,
            confidence_score=outcome.draft.confidence,
            evidence_status=outcome.review_gate.evidence_status,
            conflict_detected=outcome.conflict_analysis.conflict_detected,
            missing_evidence=outcome.verification.missing_evidence,
            requires_human_review=outcome.review_gate.requires_human_review,
            escalation_reason=outcome.review_gate.escalation_reason,
            citations_json=outcome.draft.citations,
            retrieved_chunks_json=outcome.retrieval.chunks,
            specialist_summary_json=specialist_summary,
        )

        self.enquiry_repo.create_agent_run_with_messages(
            enquiry_id=enquiry.id,
            organization_id=user.organization_id,
            orchestration_status=outcome.orchestration_status,
            total_latency_ms=outcome.total_latency_ms,
            retry_count=outcome.retry_count,
            error_message=outcome.error_message,
            started_at=started_at,
            completed_at=completed_at,
            steps=[s.model_dump(mode="json") for s in outcome.steps],
        )

        self.enquiry_repo.append_audit_event(
            organization_id=user.organization_id,
            actor_user_id=user.id,
            actor_role=user.role,
            action="enquiry.submitted",
            resource_type="enquiry",
            resource_id=str(enquiry.id),
            ip_address=ip_address,
            metadata_json={
                "category": enquiry.category,
                "status": enquiry.status,
                "requires_human_review": enquiry.requires_human_review,
            },
        )
        self.db.commit()

        loaded = self.enquiry_repo.get_enquiry(
            organization_id=user.organization_id,
            enquiry_id=enquiry.id,
        )
        assert loaded is not None
        return serialize_enquiry(loaded)

    def list_enquiries(
        self,
        *,
        user: User,
        status_filter: str | None = None,
        category: str | None = None,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[EnquiryResponse]:
        # Strict student isolation: students see only their own enquiries
        student_scope = user.id if user.role == "student" else None
        rows = self.enquiry_repo.list_enquiries(
            organization_id=user.organization_id,
            student_id=student_scope,
            status=status_filter,
            category=category,
            search=search,
            limit=limit,
            offset=offset,
        )
        return [serialize_enquiry(e) for e in rows]

    def get_enquiry(self, *, user: User, enquiry_id: UUID) -> EnquiryResponse:
        student_scope = user.id if user.role == "student" else None
        enquiry = self.enquiry_repo.get_enquiry(
            organization_id=user.organization_id,
            enquiry_id=enquiry_id,
            student_id=student_scope,
        )
        if enquiry is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enquiry not found.")
        return serialize_enquiry(enquiry)
