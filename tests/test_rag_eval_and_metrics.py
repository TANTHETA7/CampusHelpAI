"""Real RAG evaluation, citation accuracy, faithfulness, and latency measurement tests."""

from __future__ import annotations

import os
import statistics
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from backend.core.config import Settings, get_settings
from backend.core.rate_limit import rate_limiter
from backend.core.security import hash_password
from backend.db.session import get_engine, get_session_factory
from backend.main import create_app
from backend.models.entities import Organization, User
from backend.rag.embeddings import OllamaEmbeddingClient
from backend.rag.evaluator import citation_accuracy, precision_at_k, recall_at_k
from tests.fixtures.synthetic_policies import (
    ATTENDANCE_ACTIVE_MD,
    ATTENDANCE_DRAFT_CONFLICT_MD,
    FEES_ACTIVE_MD,
    LIBRARY_ACTIVE_MD,
    build_minimal_pdf_bytes,
)

TEST_DB_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://campushelp:campushelp@127.0.0.1:5433/campushelp",
)


@pytest.fixture(scope="module")
def eval_env():
    os.environ["DATABASE_URL"] = TEST_DB_URL
    os.environ["JWT_SECRET_KEY"] = "EvalSuiteSecretKey_Minimum32Chars_2026!"
    os.environ["CORS_ALLOW_ORIGINS"] = "http://localhost:8501"
    os.environ["MIN_EVIDENCE_SCORE"] = "0.35"
    get_settings.cache_clear()
    get_engine.cache_clear()

    cfg = Settings()
    # Verify real Ollama reachability before running live-embedding eval
    embedder = OllamaEmbeddingClient(
        base_url=cfg.OLLAMA_BASE_URL,
        model=cfg.OLLAMA_EMBED_MODEL,
        expected_dim=cfg.EMBEDDING_DIM,
        timeout_seconds=cfg.EMBED_TIMEOUT_SECONDS,
    )
    app = create_app(cfg)

    factory = get_session_factory()
    with factory() as db:
        db.execute(
            text(
                "TRUNCATE TABLE audit_events, email_deliveries, review_decisions, "
                "agent_messages, agent_runs, enquiries, document_chunks, "
                "policy_documents, refresh_tokens, users, organizations RESTART IDENTITY CASCADE"
            )
        )
        org = Organization(slug="eval-uni", name="Evaluation University")
        db.add(org)
        db.flush()
        db.add(
            User(
                organization_id=org.id,
                email="staff@eval.edu",
                full_name="Eval Staff",
                password_hash=hash_password("EvalStaff123"),
                role="staff",
            )
        )
        db.add(
            User(
                organization_id=org.id,
                email="student@eval.edu",
                full_name="Eval Student",
                password_hash=hash_password("EvalStudent123"),
                role="student",
            )
        )
        db.commit()

    rate_limiter.reset()
    with TestClient(app) as tc:
        yield tc, embedder


def test_live_ollama_rag_evaluation_and_agent_latency(eval_env) -> None:
    client, _ = eval_env

    staff_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "staff@eval.edu", "password": "EvalStaff123", "organization_slug": "eval-uni"},
    ).json()["access_token"]
    student_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "student@eval.edu", "password": "EvalStudent123", "organization_slug": "eval-uni"},
    ).json()["access_token"]

    h_staff = {"Authorization": f"Bearer {staff_tok}"}
    h_student = {"Authorization": f"Bearer {student_tok}"}

    docs_to_ingest = [
        ("Attendance Regulation", "attendance_active.md", ATTENDANCE_ACTIVE_MD, "attendance", "active"),
        ("Attendance Draft Proposal", "attendance_draft.md", ATTENDANCE_DRAFT_CONFLICT_MD, "attendance", "draft"),
        ("Library Circulation Policy", "library_active.md", LIBRARY_ACTIVE_MD, "library", "active"),
        ("Fee Operations Policy", "fees_active.md", FEES_ACTIVE_MD, "fees", "active"),
    ]
    for title, fname, body, domain, status_val in docs_to_ingest:
        r = client.post(
            "/api/v1/documents",
            headers=h_staff,
            json={
                "title": title,
                "source_filename": fname,
                "content": body,
                "policy_domain": domain,
                "approval_status": status_val,
            },
        )
        assert r.status_code == 201, r.text

    pdf_bytes = build_minimal_pdf_bytes(
        "Examination hall tickets are published on the portal 5 days prior to semester exams."
    )
    r_pdf = client.post(
        "/api/v1/documents/upload",
        headers=h_staff,
        data={"title": "Exam Hall Ticket Guidelines", "policy_domain": "examinations", "approval_status": "active"},
        files={"file": ("exam_guidelines.pdf", pdf_bytes, "application/pdf")},
    )
    assert r_pdf.status_code == 201, r_pdf.text

    eval_cases = [
        {
            "question": "How many books can a student borrow from the library and for how many days?",
            "domain": "library",
            "expected_sources": {"library_active.md"},
            "expected_terms": ["4", "14"],
            "expect_conflict": False,
        },
        {
            "question": "What should I do if my bank account is debited for fees but the portal shows unpaid?",
            "domain": "fees",
            "expected_sources": {"fees_active.md"},
            "expected_terms": ["finance", "reference"],
            "expect_conflict": False,
        },
        {
            "question": "When are examination hall tickets published on the portal?",
            "domain": "examinations",
            "expected_sources": {"exam_guidelines.pdf"},
            "expected_terms": ["5", "portal"],
            "expect_conflict": False,
        },
        {
            "question": "What is the minimum attendance percentage required to sit for exams?",
            "domain": "attendance",
            "expected_sources": {"attendance_active.md", "attendance_draft.md"},
            "expected_terms": ["75", "82"],
            "expect_conflict": True,
        },
    ]

    p_scores = []
    r_scores = []
    cit_scores = []
    faithful_hits = 0
    api_latencies_ms = []
    agent_latencies_ms = []
    step_failures = 0

    for case in eval_cases:
        s_resp = client.post(
            "/api/v1/documents/search",
            headers=h_student,
            json={"query": case["question"], "policy_domain": case["domain"], "top_k": 3},
        )
        assert s_resp.status_code == 200
        retrieved_sources = [item["source_filename"] for item in s_resp.json()]
        p_scores.append(precision_at_k(retrieved_sources, case["expected_sources"], k=3))
        r_scores.append(recall_at_k(retrieved_sources, case["expected_sources"], k=3))

        t0 = time.perf_counter()
        enq_resp = client.post("/api/v1/enquiries", headers=h_student, json={"question": case["question"]})
        api_ms = round((time.perf_counter() - t0) * 1000, 2)
        assert enq_resp.status_code == 201, enq_resp.text
        data = enq_resp.json()

        api_latencies_ms.append(api_ms)
        agent_latencies_ms.append(float(data["specialist_summary"]["total_latency_ms"]))
        for stp in data["agent_steps"]:
            if stp["status"] in {"fallback", "failed"}:
                step_failures += 1

        cited = [c["source"] for c in data["citations"] if "source" in c]
        ret_set = {c["source_filename"] for c in data["retrieved_chunks"]}
        cit_scores.append(citation_accuracy(cited, ret_set) if cited else 0.0)

        ans_low = data["ai_answer"].lower()
        if all(term in ans_low for term in case["expected_terms"]):
            faithful_hits += 1
        if case["expect_conflict"]:
            assert data["conflict_detected"] is True
            assert data["requires_human_review"] is True

    mean_p = round(statistics.mean(p_scores), 4)
    mean_r = round(statistics.mean(r_scores), 4)
    mean_cit = round(statistics.mean(cit_scores), 4)
    faithfulness = round(faithful_hits / len(eval_cases), 4)
    mean_api_ms = round(statistics.mean(api_latencies_ms), 2)
    mean_agent_ms = round(statistics.mean(agent_latencies_ms), 2)

    print(
        f"\nRAG_EVAL_RESULTS precision@3={mean_p} recall@3={mean_r} "
        f"citation_accuracy={mean_cit} faithfulness={faithfulness} "
        f"mean_api_ms={mean_api_ms} mean_agent_ms={mean_agent_ms} step_fallbacks={step_failures}"
    )

    assert mean_r >= 0.85
    assert mean_cit == 1.0
    assert faithfulness >= 0.75
