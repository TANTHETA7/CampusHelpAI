"""Repository operations for enquiries, agent traces, decisions, emails, and audits."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.models.entities import (
    AgentMessage,
    AgentRun,
    AuditEvent,
    EmailDelivery,
    Enquiry,
    ReviewDecision,
)


class EnquiryRepository:
    """Tenant- and role-scoped persistence for enquiries and audit trails."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_idempotency_key(
        self,
        *,
        organization_id: UUID,
        student_id: UUID,
        idempotency_key: str,
    ) -> Enquiry | None:
        return self.db.scalar(
            select(Enquiry)
            .options(
                selectinload(Enquiry.review_decision),
                selectinload(Enquiry.email_deliveries),
                selectinload(Enquiry.agent_runs).selectinload(AgentRun.messages),
            )
            .where(
                Enquiry.organization_id == organization_id,
                Enquiry.student_id == student_id,
                Enquiry.idempotency_key == idempotency_key,
            )
        )

    def get_enquiry(
        self,
        *,
        organization_id: UUID,
        enquiry_id: UUID,
        student_id: UUID | None = None,
    ) -> Enquiry | None:
        stmt = (
            select(Enquiry)
            .options(
                selectinload(Enquiry.review_decision),
                selectinload(Enquiry.email_deliveries),
                selectinload(Enquiry.agent_runs).selectinload(AgentRun.messages),
            )
            .where(
                Enquiry.organization_id == organization_id,
                Enquiry.id == enquiry_id,
            )
        )
        if student_id is not None:
            stmt = stmt.where(Enquiry.student_id == student_id)
        return self.db.scalar(stmt)

    def list_enquiries(
        self,
        *,
        organization_id: UUID,
        student_id: UUID | None = None,
        status: str | None = None,
        category: str | None = None,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Enquiry]:
        stmt = (
            select(Enquiry)
            .options(
                selectinload(Enquiry.review_decision),
                selectinload(Enquiry.email_deliveries),
                selectinload(Enquiry.agent_runs).selectinload(AgentRun.messages),
            )
            .where(Enquiry.organization_id == organization_id)
        )
        if student_id is not None:
            stmt = stmt.where(Enquiry.student_id == student_id)
        if status:
            stmt = stmt.where(Enquiry.status == status)
        if category:
            stmt = stmt.where(Enquiry.category == category)
        if search:
            stmt = stmt.where(Enquiry.question.ilike(f"%{search}%"))

        stmt = stmt.order_by(Enquiry.created_at.desc()).limit(limit).offset(offset)
        return list(self.db.scalars(stmt).all())

    def create_enquiry(
        self,
        *,
        organization_id: UUID,
        student_id: UUID,
        student_email: str,
        question: str,
        idempotency_key: str | None,
        category: str,
        status: str,
        ai_answer: str,
        confidence_score: float,
        evidence_status: str,
        conflict_detected: bool,
        missing_evidence: bool,
        requires_human_review: bool,
        escalation_reason: str,
        citations_json: list,
        retrieved_chunks_json: list,
        specialist_summary_json: dict,
    ) -> Enquiry:
        enquiry = Enquiry(
            organization_id=organization_id,
            student_id=student_id,
            student_email=student_email,
            question=question,
            idempotency_key=idempotency_key,
            category=category,
            status=status,
            ai_answer=ai_answer,
            confidence_score=confidence_score,
            evidence_status=evidence_status,
            conflict_detected=conflict_detected,
            missing_evidence=missing_evidence,
            requires_human_review=requires_human_review,
            escalation_reason=escalation_reason,
            citations_json=citations_json,
            retrieved_chunks_json=retrieved_chunks_json,
            specialist_summary_json=specialist_summary_json,
        )
        self.db.add(enquiry)
        self.db.flush()
        return enquiry

    def create_agent_run_with_messages(
        self,
        *,
        enquiry_id: UUID,
        organization_id: UUID,
        orchestration_status: str,
        total_latency_ms: float,
        retry_count: int,
        error_message: str | None,
        started_at: datetime,
        completed_at: datetime,
        steps: list[dict],
    ) -> AgentRun:
        run = AgentRun(
            enquiry_id=enquiry_id,
            organization_id=organization_id,
            orchestration_status=orchestration_status,
            total_latency_ms=total_latency_ms,
            retry_count=retry_count,
            error_message=error_message,
            started_at=started_at,
            completed_at=completed_at,
        )
        self.db.add(run)
        self.db.flush()

        for step in steps:
            msg = AgentMessage(
                agent_run_id=run.id,
                step_index=step["step_index"],
                agent_name=step["agent_name"],
                input_payload=step["input_payload"],
                output_payload=step["output_payload"],
                status=step["status"],
                attempt_count=step["attempt_count"],
                latency_ms=step["latency_ms"],
                error_detail=step.get("error_detail"),
            )
            self.db.add(msg)
        self.db.flush()
        return run

    def create_review_decision(
        self,
        *,
        enquiry: Enquiry,
        reviewer_id: UUID,
        reviewer_name: str,
        decision: str,
        reason: str,
        idempotency_key: str | None,
    ) -> ReviewDecision:
        rec = ReviewDecision(
            enquiry_id=enquiry.id,
            organization_id=enquiry.organization_id,
            reviewer_id=reviewer_id,
            reviewer_name=reviewer_name,
            decision=decision,
            reason=reason,
            idempotency_key=idempotency_key,
        )
        enquiry.status = "approved" if decision == "approve" else "rejected"
        enquiry.updated_at = datetime.now(timezone.utc)
        enquiry.review_decision = rec
        self.db.add(rec)
        self.db.flush()
        return rec

    def create_email_delivery(
        self,
        *,
        enquiry_id: UUID,
        organization_id: UUID,
        recipient_email: str,
        dispatch_status: str,
        imap_verified: bool = False,
        imap_checked_at: datetime | None = None,
        verification_detail: dict | None = None,
    ) -> EmailDelivery:
        delivery = EmailDelivery(
            enquiry_id=enquiry_id,
            organization_id=organization_id,
            recipient_email=recipient_email,
            dispatch_status=dispatch_status,
            imap_verified=imap_verified,
            imap_checked_at=imap_checked_at,
            verification_detail=verification_detail or {},
        )
        self.db.add(delivery)
        self.db.flush()
        return delivery

    def append_audit_event(
        self,
        *,
        organization_id: UUID,
        actor_user_id: UUID | None,
        actor_role: str,
        action: str,
        resource_type: str,
        resource_id: str,
        ip_address: str = "-",
        metadata_json: dict | None = None,
    ) -> AuditEvent:
        event = AuditEvent(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            ip_address=ip_address,
            metadata_json=metadata_json or {},
        )
        self.db.add(event)
        self.db.flush()
        return event

    def list_audit_events(
        self,
        *,
        organization_id: UUID,
        resource_type: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[AuditEvent]:
        stmt = select(AuditEvent).where(AuditEvent.organization_id == organization_id)
        if resource_type:
            stmt = stmt.where(AuditEvent.resource_type == resource_type)
        stmt = stmt.order_by(AuditEvent.created_at.desc()).limit(limit).offset(offset)
        return list(self.db.scalars(stmt).all())
