"""Typed Pydantic v2 message envelopes and agent contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class AgentMessageEnvelope(BaseModel):
    """Structured message envelope exchanged between logical agents."""

    trace_id: str
    sender: str
    recipient: str
    step_index: int
    payload: dict
    timestamp: datetime


class ClassificationResult(BaseModel):
    domain: Literal["attendance", "examinations", "fees", "library", "general"]
    intent: str
    key_terms: list[str] = Field(default_factory=list)
    risk_level: Literal["low", "medium", "high"] = "low"
    prompt_injection_detected: bool = False
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)


class RetrievalResult(BaseModel):
    chunks: list[dict] = Field(default_factory=list)
    max_score: float = Field(default=0.0, ge=0.0, le=1.0)
    missing_evidence: bool = True
    conflict_signals: list[str] = Field(default_factory=list)


class EvidenceVerificationResult(BaseModel):
    supported_facts: list[dict] = Field(default_factory=list)
    unsupported_gaps: list[str] = Field(default_factory=list)
    missing_evidence: bool = True
    grounded_score: float = Field(default=0.0, ge=0.0, le=1.0)
    verification_notes: str = ""


class ConflictAnalysisResult(BaseModel):
    conflict_detected: bool = False
    conflicts: list[str] = Field(default_factory=list)
    requires_staff_resolution: bool = False


class DraftResponseResult(BaseModel):
    answer: str
    citations: list[dict] = Field(default_factory=list)
    uncertain: bool = True
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class ReviewGateResult(BaseModel):
    status: Literal["pending_human_review", "eligible_for_auto_release"]
    requires_human_review: bool
    auto_release_eligible: bool
    evidence_status: Literal["supported", "missing_evidence", "conflicting", "uncertain"]
    escalation_reason: str = ""


class AgentStepTrace(BaseModel):
    step_index: int
    agent_name: str
    input_payload: dict
    output_payload: dict
    status: Literal["success", "retried", "fallback", "failed"]
    attempt_count: int = 1
    latency_ms: float = 0.0
    error_detail: str | None = None


class OrchestrationOutcome(BaseModel):
    classification: ClassificationResult
    retrieval: RetrievalResult
    verification: EvidenceVerificationResult
    conflict_analysis: ConflictAnalysisResult
    draft: DraftResponseResult
    review_gate: ReviewGateResult
    steps: list[AgentStepTrace]
    orchestration_status: Literal["completed", "completed_with_fallback", "failed"]
    total_latency_ms: float
    retry_count: int
    error_message: str | None = None
