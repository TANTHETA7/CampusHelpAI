"""Real PostgreSQL + pgvector + Alembic integration tests for Batch 1 & Batch 2 API workflows."""

from __future__ import annotations

import hashlib
import math
import os
import re
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from backend.core.config import Settings, get_settings
from backend.core.rate_limit import rate_limiter
from backend.core.security import hash_password
from backend.db.session import get_engine, get_session_factory
from backend.main import create_app
from backend.models.entities import Organization, User
from tests.fixtures.synthetic_policies import (
    ATTENDANCE_ACTIVE_MD,
    ATTENDANCE_DRAFT_CONFLICT_MD,
    LIBRARY_ACTIVE_MD,
    build_minimal_pdf_bytes,
)

TEST_DB_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://campushelp:campushelp@127.0.0.1:5433/campushelp",
)


class DeterministicTestEmbedder:
    """Deterministic 768-dim bag-of-keywords embedder for repeatable pgvector integration tests."""

    dim = 768

    def embed_text(self, text_in: str) -> list[float]:
        vec = [0.0] * self.dim
        tokens = re.findall(r"[a-z0-9]+", text_in.lower())
        if not tokens:
            vec[0] = 1.0
            return vec
        for tok in tokens:
            digest = hashlib.sha256(tok.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:2], "big") % self.dim
            vec[idx] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_text(t) for t in texts]


class DeterministicTestChat:
    """Deterministic JSON chat double returning grounded responses from supplied excerpts."""

    def chat_json(self, *, system_prompt: str, user_prompt: str) -> dict:
        if "Evidence Verification Specialist" in system_prompt:
            sources = re.findall(r"SOURCE=([^\s|]+)", user_prompt)
            if "library_active.md" in sources:
                return {
                    "supported_facts": [
                        {
                            "claim": "Registered students may borrow up to 4 general circulation books at one time for 14 calendar days.",
                            "source": "library_active.md",
                            "reference": "Borrowing Entitlement",
                        }
                    ],
                    "unsupported_gaps": [],
                    "missing_evidence": False,
                    "grounded_score": 0.92,
                    "verification_notes": "Supported by active library policy.",
                }
            if "attendance_active.md" in sources:
                return {
                    "supported_facts": [
                        {
                            "claim": "All undergraduate students must maintain a minimum of 75% attendance.",
                            "source": "attendance_active.md",
                            "reference": "Minimum Attendance Threshold",
                        }
                    ],
                    "unsupported_gaps": [],
                    "missing_evidence": False,
                    "grounded_score": 0.85,
                    "verification_notes": "Multiple attendance documents found.",
                }
            return {
                "supported_facts": [],
                "unsupported_gaps": ["No matching policy document excerpt found."],
                "missing_evidence": True,
                "grounded_score": 0.1,
                "verification_notes": "No relevant facts.",
            }

        if "Conflict Detection Specialist" in system_prompt:
            if "attendance_draft.md" in user_prompt and "attendance_active.md" in user_prompt:
                return {
                    "conflict_detected": True,
                    "conflicts": ["Active policy specifies 75% attendance whereas draft memo proposes 82%."],
                }
            return {"conflict_detected": False, "conflicts": []}

        if "Campus Helpdesk Response Specialist" in system_prompt:
            if "75%" in user_prompt:
                return {
                    "answer": "Current active policy requires 75% attendance [attendance_active.md — Minimum Attendance Threshold], while a draft memo proposes 82%. Staff confirmation is required.",
                    "uncertain": True,
                    "confidence": 0.68,
                }
            return {
                "answer": "Students may borrow up to 4 books for 14 calendar days [library_active.md — Borrowing Entitlement].",
                "uncertain": False,
                "confidence": 0.91,
            }

        return {}


@pytest.fixture(scope="module")
def integration_client():
    os.environ["DATABASE_URL"] = TEST_DB_URL
    os.environ["JWT_SECRET_KEY"] = "IntegrationTestSecretKey_Minimum32Chars_2026!"
    os.environ["CORS_ALLOW_ORIGINS"] = "http://localhost:8501"
    os.environ["MIN_EVIDENCE_SCORE"] = "0.20"
    get_settings.cache_clear()
    get_engine.cache_clear()

    settings = Settings()
    app = create_app(settings)

    from backend.api.v1 import deps

    app.dependency_overrides[deps.get_embedder] = lambda: DeterministicTestEmbedder()
    app.dependency_overrides[deps.get_chat_client] = lambda: DeterministicTestChat()

    # Clean tables before module run
    factory = get_session_factory()
    with factory() as db:
        db.execute(
            text(
                "TRUNCATE TABLE audit_events, email_deliveries, review_decisions, "
                "agent_messages, agent_runs, enquiries, document_chunks, "
                "policy_documents, refresh_tokens, users, organizations RESTART IDENTITY CASCADE"
            )
        )
        db.commit()

    rate_limiter.reset()
    with TestClient(app) as client:
        yield client, factory


def _register_and_login(client: TestClient, *, org_slug: str, email: str, password: str, name: str) -> dict:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": name,
            "organization_slug": org_slug,
            "organization_name": org_slug.title(),
        },
    )
    assert reg.status_code == 201, reg.text
    assert reg.json()["role"] == "student"

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password, "organization_slug": org_slug},
    )
    assert login.status_code == 200, login.text
    return login.json()


def test_health_readiness_and_security_headers(integration_client) -> None:
    client, _ = integration_client
    r1 = client.get("/health")
    assert r1.status_code == 200
    assert r1.json()["status"] == "ok"
    assert r1.headers["x-content-options" if False else "x-content-type-options"] == "nosniff"
    assert r1.headers["x-frame-options"] == "DENY"

    r2 = client.get("/ready")
    assert r2.status_code == 200
    assert r2.json()["database"]["ok"] is True


def test_auth_rbac_tenant_isolation_rag_agents_and_approval_flow(integration_client) -> None:
    client, factory = integration_client
    rate_limiter.reset()

    # 1. Unauthorized requests rejected
    assert client.get("/api/v1/enquiries").status_code == 401
    assert client.get("/api/v1/reviews/queue").status_code == 401

    # 2. Register two students in org-alpha and one student in org-beta
    s1 = _register_and_login(
        client, org_slug="org-alpha", email="alice@alpha.edu", password="Password123", name="Alice"
    )
    s2 = _register_and_login(
        client, org_slug="org-alpha", email="bob@alpha.edu", password="Password123", name="Bob"
    )
    s_beta = _register_and_login(
        client, org_slug="org-beta", email="carol@beta.edu", password="Password123", name="Carol"
    )

    h_s1 = {"Authorization": f"Bearer {s1['access_token']}"}
    h_s2 = {"Authorization": f"Bearer {s2['access_token']}"}
    h_beta = {"Authorization": f"Bearer {s_beta['access_token']}"}

    # 3. Refresh token rotation & logout revocation
    ref_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": s1["refresh_token"]})
    assert ref_resp.status_code == 200
    new_s1_tokens = ref_resp.json()
    h_s1 = {"Authorization": f"Bearer {new_s1_tokens['access_token']}"}
    # Reusing rotated refresh token must fail
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": s1["refresh_token"]}).status_code == 401

    # 4. Seed staff user in org-alpha and org-beta directly in DB, then login
    with factory() as db:
        org_a = db.query(Organization).filter_by(slug="org-alpha").one()
        org_b = db.query(Organization).filter_by(slug="org-beta").one()
        db.add(
            User(
                organization_id=org_a.id,
                email="staff@alpha.edu",
                full_name="Prof. Alpha",
                password_hash=hash_password("StaffPass123"),
                role="staff",
            )
        )
        db.add(
            User(
                organization_id=org_b.id,
                email="staff@beta.edu",
                full_name="Prof. Beta",
                password_hash=hash_password("StaffPass123"),
                role="staff",
            )
        )
        db.commit()

    staff_a = client.post(
        "/api/v1/auth/login",
        json={"email": "staff@alpha.edu", "password": "StaffPass123", "organization_slug": "org-alpha"},
    ).json()
    staff_b = client.post(
        "/api/v1/auth/login",
        json={"email": "staff@beta.edu", "password": "StaffPass123", "organization_slug": "org-beta"},
    ).json()
    h_staff_a = {"Authorization": f"Bearer {staff_a['access_token']}"}
    h_staff_b = {"Authorization": f"Bearer {staff_b['access_token']}"}

    # 5. RBAC checks: student forbidden from document ingestion, review queue, and audit logs
    assert (
        client.post(
            "/api/v1/documents",
            headers=h_s1,
            json={"title": "Test", "source_filename": "t.md", "content": LIBRARY_ACTIVE_MD},
        ).status_code
        == 403
    )
    assert client.get("/api/v1/reviews/queue", headers=h_s1).status_code == 403
    assert client.get("/api/v1/audit", headers=h_s1).status_code == 403

    # 6. Staff ingests Markdown & PDF documents into org-alpha
    doc_lib = client.post(
        "/api/v1/documents",
        headers=h_staff_a,
        json={
            "title": "Library Circulation Policy",
            "source_filename": "library_active.md",
            "content": LIBRARY_ACTIVE_MD,
            "policy_domain": "library",
            "approval_status": "active",
        },
    )
    assert doc_lib.status_code == 201, doc_lib.text

    doc_att = client.post(
        "/api/v1/documents",
        headers=h_staff_a,
        json={
            "title": "Attendance Policy",
            "source_filename": "attendance_active.md",
            "content": ATTENDANCE_ACTIVE_MD,
            "policy_domain": "attendance",
            "approval_status": "active",
        },
    )
    assert doc_att.status_code == 201

    doc_draft = client.post(
        "/api/v1/documents",
        headers=h_staff_a,
        json={
            "title": "Draft Attendance Proposal",
            "source_filename": "attendance_draft.md",
            "content": ATTENDANCE_DRAFT_CONFLICT_MD,
            "policy_domain": "attendance",
            "approval_status": "draft",
        },
    )
    assert doc_draft.status_code == 201

    pdf_bytes = build_minimal_pdf_bytes("Exam hall tickets are issued 5 days before semester exams.")
    pdf_upload = client.post(
        "/api/v1/documents/upload",
        headers=h_staff_a,
        data={"title": "Exam Hall Ticket PDF", "policy_domain": "examinations", "approval_status": "active"},
        files={"file": ("exam_rules.pdf", pdf_bytes, "application/pdf")},
    )
    assert pdf_upload.status_code == 201, pdf_upload.text

    # 7. Tenant isolation on documents: org-beta cannot see org-alpha docs
    assert len(client.get("/api/v1/documents", headers=h_s1).json()) == 4
    assert len(client.get("/api/v1/documents", headers=h_beta).json()) == 0

    # 8. Student 1 submits library enquiry (grounded, eligible) + idempotency check
    idem = f"idem-{uuid4()}"
    enq_lib = client.post(
        "/api/v1/enquiries",
        headers=h_s1,
        json={"question": "How many books can a student borrow from the library?", "idempotency_key": idem},
    )
    assert enq_lib.status_code == 201, enq_lib.text
    d_lib = enq_lib.json()
    assert d_lib["official_decision"] is False
    assert d_lib["citations"][0]["source"] == "library_active.md"
    assert len(d_lib["agent_steps"]) == 6

    # Duplicate submit with same idempotency_key returns existing record
    enq_lib_dup = client.post(
        "/api/v1/enquiries",
        headers=h_s1,
        json={"question": "How many books can a student borrow from the library?", "idempotency_key": idem},
    )
    assert enq_lib_dup.status_code == 201
    assert enq_lib_dup.json()["id"] == d_lib["id"]

    # 9. Student 1 submits conflicting attendance enquiry -> mandatory human review
    enq_att = client.post(
        "/api/v1/enquiries",
        headers=h_s1,
        json={"question": "What is the minimum attendance required for exams?"},
    )
    assert enq_att.status_code == 201, enq_att.text
    d_att = enq_att.json()
    assert d_att["conflict_detected"] is True
    assert d_att["requires_human_review"] is True
    assert d_att["status"] == "pending_human_review"
    assert d_att["official_decision"] is False

    # 10. Student & Tenant isolation on enquiries
    assert len(client.get("/api/v1/enquiries", headers=h_s1).json()) == 2
    assert len(client.get("/api/v1/enquiries", headers=h_s2).json()) == 0
    assert client.get(f"/api/v1/enquiries/{d_att['id']}", headers=h_s2).status_code == 404
    assert client.get(f"/api/v1/enquiries/{d_att['id']}", headers=h_staff_b).status_code == 404
    assert client.get("/api/v1/reviews/queue", headers=h_staff_b).json()["total_count"] == 0

    # 11. Staff A reviews queue, approves attendance enquiry, rejects duplicate decision
    q_resp = client.get("/api/v1/reviews/queue", headers=h_staff_a)
    assert q_resp.status_code == 200
    assert q_resp.json()["total_count"] == 2

    approve_resp = client.post(
        f"/api/v1/reviews/{d_att['id']}/decision",
        headers=h_staff_a,
        json={"decision": "approve", "reason": "Confirmed 75% circular REG-ATT-2026-01 is effective."},
    )
    assert approve_resp.status_code == 200, approve_resp.text
    approved_data = approve_resp.json()
    assert approved_data["status"] == "approved"
    assert approved_data["official_decision"] is True
    assert approved_data["review_decision"]["reviewer_name"] == "Prof. Alpha"
    assert approved_data["latest_email_delivery"]["dispatch_status"] == "not_configured"

    # Duplicate decision returns 409 Conflict
    dup_dec = client.post(
        f"/api/v1/reviews/{d_att['id']}/decision",
        headers=h_staff_a,
        json={"decision": "reject", "reason": "Attempt overwrite"},
    )
    assert dup_dec.status_code == 409

    # Reject library enquiry
    rej_resp = client.post(
        f"/api/v1/reviews/{d_lib['id']}/decision",
        headers=h_staff_a,
        json={"decision": "reject", "reason": "Needs custom department addendum."},
    )
    assert rej_resp.status_code == 200
    assert rej_resp.json()["status"] == "rejected"
    assert rej_resp.json()["official_decision"] is False

    # Audit log contains recorded events
    audits = client.get("/api/v1/audit", headers=h_staff_a)
    assert audits.status_code == 200
    actions = {a["action"] for a in audits.json()}
    assert {"user.registered", "document.ingested", "enquiry.submitted", "enquiry.approved", "enquiry.rejected"} <= actions
