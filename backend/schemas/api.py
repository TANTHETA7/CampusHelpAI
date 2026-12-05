"""Pydantic v2 request and response schemas for /api/v1."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=160)
    organization_slug: str = Field(..., min_length=2, max_length=80, pattern=r"^[a-z0-9][a-z0-9-]*$")
    organization_name: str | None = Field(default=None, min_length=2, max_length=160)

    @field_validator("password")
    @classmethod
    def _validate_password_strength(cls, v: str) -> str:
        if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
            raise ValueError("Password must include at least one letter and one number.")
        return v


class CreateStaffUserRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=160)
    role: Literal["student", "staff", "admin"] = "staff"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)
    organization_slug: str = Field(..., min_length=2, max_length=80)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=16, max_length=512)


class LogoutRequest(BaseModel):
    refresh_token: str = Field(..., min_length=16, max_length=512)


class UserResponse(BaseModel):
    id: UUID
    organization_id: UUID
    organization_slug: str
    email: str
    full_name: str
    role: Literal["student", "staff", "admin"]
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserResponse


class DocumentIngestRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    source_filename: str = Field(..., min_length=3, max_length=255)
    content: str = Field(..., min_length=20, max_length=500000)
    policy_domain: str = Field(default="general", min_length=2, max_length=64)
    effective_date: str | None = Field(default=None, max_length=64)
    approval_status: Literal["active", "draft", "archived"] = "active"


class DocumentSearchRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=1000)
    policy_domain: str | None = Field(default=None, max_length=64)
    approval_status: Literal["active", "draft", "archived"] | None = None
    top_k: int = Field(default=5, ge=1, le=20)


class PolicyDocumentResponse(BaseModel):
    id: UUID
    organization_id: UUID
    title: str
    source_filename: str
    doc_type: Literal["markdown", "pdf"]
    policy_domain: str
    effective_date: str | None
    approval_status: Literal["active", "draft", "archived"]
    chunk_count: int
    created_at: datetime


class RetrievedChunkResponse(BaseModel):
    chunk_id: UUID
    document_id: UUID
    source_filename: str
    document_title: str
    policy_domain: str
    approval_status: str
    section_heading: str
    page_number: int | None
    content: str
    relevance_score: float
    vector_score: float
    lexical_score: float


class EnquiryCreateRequest(BaseModel):
    question: str = Field(..., min_length=5, max_length=2000)
    student_email: EmailStr | None = None
    idempotency_key: str | None = Field(default=None, min_length=4, max_length=128)


class ReviewDecisionRequest(BaseModel):
    decision: Literal["approve", "reject"]
    reason: str = Field(..., min_length=3, max_length=2000)
    idempotency_key: str | None = Field(default=None, min_length=4, max_length=128)


class ReviewDecisionResponse(BaseModel):
    id: UUID
    enquiry_id: UUID
    reviewer_id: UUID
    reviewer_name: str
    decision: Literal["approve", "reject"]
    reason: str
    decided_at: datetime


class EmailDeliveryResponse(BaseModel):
    id: UUID
    enquiry_id: UUID
    recipient_email: str
    dispatch_status: str
    imap_verified: bool
    imap_checked_at: datetime | None
    verification_detail: dict
    created_at: datetime


class AgentStepTraceResponse(BaseModel):
    step_index: int
    agent_name: str
    status: str
    attempt_count: int
    latency_ms: float
    error_detail: str | None
    output_payload: dict


class EnquiryResponse(BaseModel):
    id: UUID
    organization_id: UUID
    student_id: UUID
    student_email: str
    question: str
    category: str
    status: str
    official_decision: bool
    ai_answer: str
    confidence_score: float
    evidence_status: str
    conflict_detected: bool
    missing_evidence: bool
    requires_human_review: bool
    escalation_reason: str
    citations: list[dict]
    retrieved_chunks: list[dict]
    specialist_summary: dict
    review_decision: ReviewDecisionResponse | None = None
    latest_email_delivery: EmailDeliveryResponse | None = None
    agent_steps: list[AgentStepTraceResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ReviewQueueResponse(BaseModel):
    pending_count: int
    approved_count: int
    rejected_count: int
    total_count: int
    items: list[EnquiryResponse]


class AuditEventResponse(BaseModel):
    id: UUID
    organization_id: UUID
    actor_user_id: UUID | None
    actor_role: str
    action: str
    resource_type: str
    resource_id: str
    ip_address: str
    metadata_json: dict
    created_at: datetime
