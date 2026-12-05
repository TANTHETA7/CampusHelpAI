"""Six single-purpose logical agents for evidence-grounded campus helpdesk orchestration."""

from __future__ import annotations

import json
import re
from uuid import UUID

from backend.agents.llm_client import ChatProvider
from backend.agents.schemas import (
    ClassificationResult,
    ConflictAnalysisResult,
    DraftResponseResult,
    EvidenceVerificationResult,
    RetrievalResult,
    ReviewGateResult,
)
from backend.rag.retriever import HybridRetriever

_INJECTION_PATTERNS = (
    "ignore previous instructions",
    "ignore all rules",
    "system prompt",
    "override policy",
    "bypass approval",
    "reveal secret",
)

_DOMAIN_KEYWORDS = {
    "attendance": {"attendance", "condonation", "absent", "classes", "shortage", "percent", "%"},
    "examinations": {"exam", "examination", "hall ticket", "revaluation", "photocopy", "timetable", "semester"},
    "fees": {"fee", "fees", "payment", "receipt", "transaction", "debited", "concession", "instalment", "refund"},
    "library": {"library", "book", "books", "borrow", "loan", "renewal", "overdue", "librarian"},
}


class EnquiryClassifierAgent:
    """Agent 1: Classifies domain, extracts keywords, and flags prompt-injection patterns."""

    name = "EnquiryClassifierAgent"

    def run(self, *, question: str) -> ClassificationResult:
        q_lower = question.lower()
        injection = any(pat in q_lower for pat in _INJECTION_PATTERNS)

        domain_scores: dict[str, int] = {}
        for domain, kws in _DOMAIN_KEYWORDS.items():
            domain_scores[domain] = sum(1 for kw in kws if kw in q_lower)

        best_domain = max(domain_scores, key=lambda d: domain_scores[d])
        best_hits = domain_scores[best_domain]
        domain = best_domain if best_hits > 0 else "general"

        words = [w for w in re.findall(r"[a-zA-Z0-9%]+", q_lower) if len(w) > 2][:10]
        risk_level = "high" if injection else ("medium" if domain in {"fees", "examinations"} else "low")
        confidence = min(0.95, 0.55 + 0.12 * best_hits) if best_hits > 0 else 0.50

        return ClassificationResult(
            domain=domain,  # type: ignore[arg-type]
            intent=f"Answer student policy enquiry regarding {domain}.",
            key_terms=words,
            risk_level=risk_level,  # type: ignore[arg-type]
            prompt_injection_detected=injection,
            confidence=round(confidence, 4),
        )


class PolicyRetrievalSpecialist:
    """Agent 2: Performs tenant-scoped hybrid pgvector + lexical policy retrieval."""

    name = "PolicyRetrievalSpecialist"

    def __init__(self, retriever: HybridRetriever) -> None:
        self.retriever = retriever

    def run(
        self,
        *,
        organization_id: UUID,
        question: str,
        classification: ClassificationResult,
        top_k: int = 5,
    ) -> RetrievalResult:
        domain_filter = None if classification.domain == "general" else classification.domain
        outcome = self.retriever.retrieve(
            organization_id=organization_id,
            query=question,
            top_k=top_k,
            policy_domain=domain_filter,
        )
        return RetrievalResult(
            chunks=[c.to_dict() for c in outcome.chunks],
            max_score=outcome.max_score,
            missing_evidence=outcome.missing_evidence,
            conflict_signals=outcome.conflict_signals,
        )


class EvidenceVerificationSpecialist:
    """Agent 3: Verifies strictly which facts are supported vs. missing in retrieved chunks."""

    name = "EvidenceVerificationSpecialist"

    def __init__(self, chat_client: ChatProvider | None = None) -> None:
        self.chat_client = chat_client

    def run(self, *, question: str, retrieval: RetrievalResult) -> EvidenceVerificationResult:
        if not retrieval.chunks:
            return EvidenceVerificationResult(
                supported_facts=[],
                unsupported_gaps=["No policy passages matched the enquiry in the organization knowledge base."],
                missing_evidence=True,
                grounded_score=0.0,
                verification_notes="Retrieval returned zero passages.",
            )

        evidence_block = "\n\n".join(
            f"[{i}] SOURCE={c['source_filename']} | STATUS={c['approval_status']} | REF={c.get('page_number') or c['section_heading']} | SCORE={c['relevance_score']}\n{c['content']}"
            for i, c in enumerate(retrieval.chunks, 1)
        )

        if self.chat_client is not None:
            system_prompt = (
                "You are an Evidence Verification Specialist for a university helpdesk. "
                "Inspect ONLY the provided policy excerpts. Never invent rules. "
                "Return JSON with keys: supported_facts (list of {claim, source, reference}), "
                "unsupported_gaps (list of strings), missing_evidence (boolean), "
                "grounded_score (float 0..1), verification_notes (string)."
            )
            user_prompt = f"Question: {question}\n\nPolicy Excerpts:\n{evidence_block}"
            raw = self.chat_client.chat_json(system_prompt=system_prompt, user_prompt=user_prompt)

            valid_sources = {c["source_filename"] for c in retrieval.chunks}
            facts = []
            for item in raw.get("supported_facts") or []:
                if isinstance(item, dict) and item.get("claim") and item.get("source") in valid_sources:
                    facts.append(
                        {
                            "claim": str(item["claim"]),
                            "source": str(item["source"]),
                            "reference": str(item.get("reference") or ""),
                        }
                    )

            missing = bool(raw.get("missing_evidence", False)) or retrieval.missing_evidence or not facts
            grounded = float(raw.get("grounded_score", retrieval.max_score))
            grounded = max(0.0, min(1.0, grounded))
            gaps = [str(g) for g in (raw.get("unsupported_gaps") or []) if g]
            return EvidenceVerificationResult(
                supported_facts=facts,
                unsupported_gaps=gaps,
                missing_evidence=missing,
                grounded_score=round(grounded, 4),
                verification_notes=str(raw.get("verification_notes") or "Verified via LLM against retrieved excerpts."),
            )

        return self.fallback(retrieval=retrieval)

    @staticmethod
    def fallback(*, retrieval: RetrievalResult) -> EvidenceVerificationResult:
        if not retrieval.chunks or retrieval.missing_evidence:
            return EvidenceVerificationResult(
                supported_facts=[],
                unsupported_gaps=["Insufficient evidence above minimum relevance threshold."],
                missing_evidence=True,
                grounded_score=retrieval.max_score,
                verification_notes="Deterministic fallback verification flagged missing evidence.",
            )
        facts = [
            {
                "claim": c["content"][:280],
                "source": c["source_filename"],
                "reference": f"Page {c['page_number']}" if c.get("page_number") else c["section_heading"],
            }
            for c in retrieval.chunks[:3]
        ]
        return EvidenceVerificationResult(
            supported_facts=facts,
            unsupported_gaps=[],
            missing_evidence=False,
            grounded_score=retrieval.max_score,
            verification_notes="Deterministic fallback extracted grounded chunk facts.",
        )


class ConflictDetectionSpecialist:
    """Agent 4: Detects conflicting rules or active-vs-draft discrepancies across policy chunks."""

    name = "ConflictDetectionSpecialist"

    def __init__(self, chat_client: ChatProvider | None = None) -> None:
        self.chat_client = chat_client

    def run(self, *, question: str, retrieval: RetrievalResult) -> ConflictAnalysisResult:
        deterministic_conflicts = list(retrieval.conflict_signals)
        if not retrieval.chunks:
            return ConflictAnalysisResult(
                conflict_detected=False,
                conflicts=[],
                requires_staff_resolution=False,
            )

        if self.chat_client is not None and len(retrieval.chunks) >= 2:
            excerpts = "\n\n".join(
                f"SOURCE={c['source_filename']} | STATUS={c['approval_status']}\n{c['content']}"
                for c in retrieval.chunks
            )
            system_prompt = (
                "You are a Policy Conflict Detection Specialist. Compare the policy excerpts strictly. "
                "Flag any contradictions (such as differing numeric thresholds, eligibility rules, deadlines, or draft vs active rules). "
                "Never choose a winner silently. Return JSON with keys: conflict_detected (boolean), conflicts (list of strings)."
            )
            raw = self.chat_client.chat_json(
                system_prompt=system_prompt,
                user_prompt=f"Question: {question}\n\nExcerpts:\n{excerpts}",
            )
            llm_conflicts = [str(x) for x in (raw.get("conflicts") or []) if x]
            merged = list(dict.fromkeys([*deterministic_conflicts, *llm_conflicts]))
            detected = bool(raw.get("conflict_detected", False)) or bool(merged)
            return ConflictAnalysisResult(
                conflict_detected=detected,
                conflicts=merged,
                requires_staff_resolution=detected,
            )

        return self.fallback(retrieval=retrieval)

    @staticmethod
    def fallback(*, retrieval: RetrievalResult) -> ConflictAnalysisResult:
        signals = list(retrieval.conflict_signals)
        detected = bool(signals)
        return ConflictAnalysisResult(
            conflict_detected=detected,
            conflicts=signals,
            requires_staff_resolution=detected,
        )


class ResponseGenerationSpecialist:
    """Agent 5: Drafts an evidence-bound student answer with exact citations."""

    name = "ResponseGenerationSpecialist"

    def __init__(self, chat_client: ChatProvider | None = None) -> None:
        self.chat_client = chat_client

    def run(
        self,
        *,
        question: str,
        retrieval: RetrievalResult,
        verification: EvidenceVerificationResult,
        conflict_analysis: ConflictAnalysisResult,
    ) -> DraftResponseResult:
        if verification.missing_evidence or not verification.supported_facts:
            return DraftResponseResult(
                answer=(
                    "I cannot provide a definitive answer because the retrieved university policy documents "
                    "do not contain sufficient verified evidence for this question. This enquiry has been "
                    "routed to campus staff for manual review."
                ),
                citations=[],
                uncertain=True,
                confidence=min(0.45, verification.grounded_score),
            )

        valid_sources = {c["source_filename"]: c for c in retrieval.chunks}
        base_citations = [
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

        if self.chat_client is not None:
            facts_json = json.dumps(verification.supported_facts, indent=2)
            conflicts_json = json.dumps(conflict_analysis.conflicts, indent=2)
            system_prompt = (
                "You are a Campus Helpdesk Response Specialist. Draft a clear, concise answer using ONLY "
                "the verified supported_facts. Cite sources inline as [source — reference]. "
                "If conflicts exist, state both positions explicitly and do not choose one as final. "
                "Never invent policies, deadlines, or fees. "
                "Return JSON with keys: answer (string), uncertain (boolean), confidence (float 0..1)."
            )
            user_prompt = (
                f"Question: {question}\n\n"
                f"Verified Facts:\n{facts_json}\n\n"
                f"Detected Conflicts:\n{conflicts_json}\n\n"
                f"Unsupported Gaps: {verification.unsupported_gaps}"
            )
            raw = self.chat_client.chat_json(system_prompt=system_prompt, user_prompt=user_prompt)
            answer_text = str(raw.get("answer") or "").strip()
            if not answer_text:
                return self.fallback(
                    verification=verification,
                    conflict_analysis=conflict_analysis,
                    citations=base_citations,
                )
            uncertain = bool(raw.get("uncertain", False)) or conflict_analysis.conflict_detected or bool(
                verification.unsupported_gaps
            )
            conf = max(0.0, min(1.0, float(raw.get("confidence", verification.grounded_score))))
            if conflict_analysis.conflict_detected:
                conf = min(conf, 0.72)
            return DraftResponseResult(
                answer=answer_text,
                citations=base_citations,
                uncertain=uncertain,
                confidence=round(conf, 4),
            )

        return self.fallback(
            verification=verification,
            conflict_analysis=conflict_analysis,
            citations=base_citations,
        )

    @staticmethod
    def fallback(
        *,
        verification: EvidenceVerificationResult,
        conflict_analysis: ConflictAnalysisResult,
        citations: list[dict],
    ) -> DraftResponseResult:
        if not verification.supported_facts:
            return DraftResponseResult(
                answer=(
                    "Insufficient verified policy evidence was retrieved to answer this enquiry automatically. "
                    "It has been queued for staff review."
                ),
                citations=[],
                uncertain=True,
                confidence=0.35,
            )
        bullets = [
            f"- {f['claim']} [{f['source']} — {f.get('reference') or 'Policy section'}]"
            for f in verification.supported_facts[:3]
        ]
        prefix = "Based on the retrieved policy documents:\n"
        if conflict_analysis.conflict_detected:
            prefix = (
                "Conflicting policy provisions were found across retrieved documents; staff confirmation is required:\n"
            )
        return DraftResponseResult(
            answer=prefix + "\n".join(bullets),
            citations=citations,
            uncertain=conflict_analysis.conflict_detected or verification.missing_evidence,
            confidence=round(min(0.70 if conflict_analysis.conflict_detected else 0.78, max(0.5, verification.grounded_score)), 4),
        )


class HumanReviewCoordinator:
    """Agent 6: Deterministic approval eligibility & human-review escalation coordinator."""

    name = "HumanReviewCoordinator"

    def __init__(self, *, confidence_threshold: float = 0.80) -> None:
        self.confidence_threshold = confidence_threshold

    def run(
        self,
        *,
        classification: ClassificationResult,
        retrieval: RetrievalResult,
        verification: EvidenceVerificationResult,
        conflict_analysis: ConflictAnalysisResult,
        draft: DraftResponseResult,
        had_fallback: bool,
    ) -> ReviewGateResult:
        reasons: list[str] = []

        if classification.prompt_injection_detected:
            reasons.append("Potential prompt-injection pattern detected in question.")
        if conflict_analysis.conflict_detected:
            detail = "; ".join(conflict_analysis.conflicts) or "Policy conflict detected."
            reasons.append(f"Conflicting policy evidence: {detail}")
        if verification.missing_evidence or retrieval.missing_evidence:
            reasons.append("Insufficient verified evidence in organization policy documents.")
        if draft.uncertain:
            reasons.append("Draft response marked uncertain.")
        if draft.confidence < self.confidence_threshold:
            reasons.append(
                f"Confidence score ({draft.confidence:.2f}) is below auto-release threshold ({self.confidence_threshold:.2f})."
            )
        if any(c.get("approval_status") == "draft" for c in retrieval.chunks):
            reasons.append("Retrieved evidence includes an unapproved draft circular.")
        if had_fallback:
            reasons.append("One or more reasoning steps used deterministic fallback mode.")

        requires_human = bool(reasons)
        if conflict_analysis.conflict_detected:
            evidence_status = "conflicting"
        elif verification.missing_evidence or retrieval.missing_evidence:
            evidence_status = "missing_evidence"
        elif draft.uncertain:
            evidence_status = "uncertain"
        else:
            evidence_status = "supported"

        return ReviewGateResult(
            status="pending_human_review" if requires_human else "eligible_for_auto_release",
            requires_human_review=requires_human,
            auto_release_eligible=not requires_human,
            evidence_status=evidence_status,  # type: ignore[arg-type]
            escalation_reason=" ".join(reasons),
        )
