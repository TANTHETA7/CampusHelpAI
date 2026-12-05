"""Orchestration engine coordinating the 6 logical agents with retries, timeouts, and provenance."""

from __future__ import annotations

import time
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from typing import TypeVar
from uuid import UUID

from backend.agents.agents import (
    ConflictDetectionSpecialist,
    EnquiryClassifierAgent,
    EvidenceVerificationSpecialist,
    HumanReviewCoordinator,
    PolicyRetrievalSpecialist,
    ResponseGenerationSpecialist,
)
from backend.agents.llm_client import ChatProvider
from backend.agents.schemas import (
    AgentMessageEnvelope,
    AgentStepTrace,
    OrchestrationOutcome,
)
from backend.rag.retriever import HybridRetriever

T = TypeVar("T")


class HelpdeskOrchestrator:
    """Executes the 6-agent pipeline with structured envelopes, bounded retries, and fallbacks."""

    def __init__(
        self,
        *,
        retriever: HybridRetriever,
        chat_client: ChatProvider | None,
        confidence_threshold: float = 0.80,
        max_step_retries: int = 1,
    ) -> None:
        self.classifier = EnquiryClassifierAgent()
        self.retriever_agent = PolicyRetrievalSpecialist(retriever)
        self.verifier = EvidenceVerificationSpecialist(chat_client)
        self.conflict_detector = ConflictDetectionSpecialist(chat_client)
        self.responder = ResponseGenerationSpecialist(chat_client)
        self.review_coordinator = HumanReviewCoordinator(confidence_threshold=confidence_threshold)
        self.max_step_retries = max_step_retries

    def _run_step(
        self,
        *,
        trace_id: str,
        step_index: int,
        sender: str,
        agent_name: str,
        input_payload: dict,
        fn: Callable[[], T],
        fallback_fn: Callable[[], T] | None = None,
    ) -> tuple[T, AgentStepTrace, int, bool]:
        envelope = AgentMessageEnvelope(
            trace_id=trace_id,
            sender=sender,
            recipient=agent_name,
            step_index=step_index,
            payload=input_payload,
            timestamp=datetime.now(timezone.utc),
        )
        started = time.perf_counter()
        attempts = 0
        last_error: str | None = None

        for attempt in range(1, self.max_step_retries + 2):
            attempts = attempt
            try:
                result = fn()
                latency = round((time.perf_counter() - started) * 1000, 2)
                status = "retried" if attempt > 1 else "success"
                trace = AgentStepTrace(
                    step_index=step_index,
                    agent_name=agent_name,
                    input_payload=envelope.model_dump(mode="json"),
                    output_payload=result.model_dump(mode="json"),  # type: ignore[attr-defined]
                    status=status,
                    attempt_count=attempts,
                    latency_ms=latency,
                    error_detail=last_error,
                )
                return result, trace, attempts - 1, False
            except Exception as exc:
                last_error = str(exc)

        if fallback_fn is not None:
            fb_result = fallback_fn()
            latency = round((time.perf_counter() - started) * 1000, 2)
            trace = AgentStepTrace(
                step_index=step_index,
                agent_name=agent_name,
                input_payload=envelope.model_dump(mode="json"),
                output_payload=fb_result.model_dump(mode="json"),  # type: ignore[attr-defined]
                status="fallback",
                attempt_count=attempts,
                latency_ms=latency,
                error_detail=last_error,
            )
            return fb_result, trace, attempts - 1, True

        latency = round((time.perf_counter() - started) * 1000, 2)
        raise RuntimeError(f"Step {agent_name} failed after {attempts} attempts ({latency} ms): {last_error}")

    def run(self, *, organization_id: UUID, question: str) -> OrchestrationOutcome:
        total_start = time.perf_counter()
        trace_id = str(uuid.uuid4())
        traces: list[AgentStepTrace] = []
        total_retries = 0
        used_fallback = False

        # Step 1: Enquiry Classifier
        classification, tr1, r1, fb1 = self._run_step(
            trace_id=trace_id,
            step_index=1,
            sender="Orchestrator",
            agent_name=self.classifier.name,
            input_payload={"question": question},
            fn=lambda: self.classifier.run(question=question),
        )
        traces.append(tr1)
        total_retries += r1
        used_fallback = used_fallback or fb1

        # Step 2: Policy Retrieval Specialist
        retrieval, tr2, r2, fb2 = self._run_step(
            trace_id=trace_id,
            step_index=2,
            sender=self.classifier.name,
            agent_name=self.retriever_agent.name,
            input_payload={"domain": classification.domain, "query": question},
            fn=lambda: self.retriever_agent.run(
                organization_id=organization_id,
                question=question,
                classification=classification,
            ),
        )
        traces.append(tr2)
        total_retries += r2
        used_fallback = used_fallback or fb2

        # Step 3: Evidence Verification Specialist
        verification, tr3, r3, fb3 = self._run_step(
            trace_id=trace_id,
            step_index=3,
            sender=self.retriever_agent.name,
            agent_name=self.verifier.name,
            input_payload={"chunk_count": len(retrieval.chunks), "max_score": retrieval.max_score},
            fn=lambda: self.verifier.run(question=question, retrieval=retrieval),
            fallback_fn=lambda: self.verifier.fallback(retrieval=retrieval),
        )
        traces.append(tr3)
        total_retries += r3
        used_fallback = used_fallback or fb3

        # Step 4: Conflict Detection Specialist
        conflict_analysis, tr4, r4, fb4 = self._run_step(
            trace_id=trace_id,
            step_index=4,
            sender=self.verifier.name,
            agent_name=self.conflict_detector.name,
            input_payload={"conflict_signals": retrieval.conflict_signals},
            fn=lambda: self.conflict_detector.run(question=question, retrieval=retrieval),
            fallback_fn=lambda: self.conflict_detector.fallback(retrieval=retrieval),
        )
        traces.append(tr4)
        total_retries += r4
        used_fallback = used_fallback or fb4

        # Step 5: Response Generation Specialist
        valid_sources = {c["source_filename"]: c for c in retrieval.chunks}
        fallback_citations = [
            {
                "document_id": valid_sources[f["source"]]["document_id"],
                "source": f["source"],
                "title": valid_sources[f["source"]]["document_title"],
                "reference": f.get("reference") or valid_sources[f["source"]]["section_heading"],
                "claim": f["claim"],
                "approval_status": valid_sources[f["source"]]["approval_status"],
            }
            for f in verification.supported_facts
            if f.get("source") in valid_sources
        ]
        draft, tr5, r5, fb5 = self._run_step(
            trace_id=trace_id,
            step_index=5,
            sender=self.conflict_detector.name,
            agent_name=self.responder.name,
            input_payload={
                "supported_fact_count": len(verification.supported_facts),
                "conflict_detected": conflict_analysis.conflict_detected,
            },
            fn=lambda: self.responder.run(
                question=question,
                retrieval=retrieval,
                verification=verification,
                conflict_analysis=conflict_analysis,
            ),
            fallback_fn=lambda: self.responder.fallback(
                verification=verification,
                conflict_analysis=conflict_analysis,
                citations=fallback_citations,
            ),
        )
        traces.append(tr5)
        total_retries += r5
        used_fallback = used_fallback or fb5

        # Step 6: Human Review Coordinator
        review_gate, tr6, r6, fb6 = self._run_step(
            trace_id=trace_id,
            step_index=6,
            sender=self.responder.name,
            agent_name=self.review_coordinator.name,
            input_payload={
                "confidence": draft.confidence,
                "conflict_detected": conflict_analysis.conflict_detected,
                "missing_evidence": verification.missing_evidence,
            },
            fn=lambda: self.review_coordinator.run(
                classification=classification,
                retrieval=retrieval,
                verification=verification,
                conflict_analysis=conflict_analysis,
                draft=draft,
                had_fallback=used_fallback,
            ),
        )
        traces.append(tr6)
        total_retries += r6

        total_ms = round((time.perf_counter() - total_start) * 1000, 2)
        return OrchestrationOutcome(
            classification=classification,
            retrieval=retrieval,
            verification=verification,
            conflict_analysis=conflict_analysis,
            draft=draft,
            review_gate=review_gate,
            steps=traces,
            orchestration_status="completed_with_fallback" if used_fallback else "completed",
            total_latency_ms=total_ms,
            retry_count=total_retries,
            error_message=None,
        )
