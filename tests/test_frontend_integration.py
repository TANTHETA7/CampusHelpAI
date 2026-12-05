"""Streamlit AppTest integration suite connected to live FastAPI routes via TestClient bridge."""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

import pytest
import streamlit as st
from fastapi.testclient import TestClient
from sqlalchemy import text
from streamlit.testing.v1 import AppTest

from backend.core.config import Settings, get_settings
from backend.core.rate_limit import rate_limiter
from backend.core.security import hash_password
from backend.db.session import get_engine, get_session_factory
from backend.main import create_app
from backend.models.entities import Organization, User
from tests.fixtures.synthetic_policies import ATTENDANCE_ACTIVE_MD, ATTENDANCE_DRAFT_CONFLICT_MD
from tests.test_db_api_integration import DeterministicTestChat, DeterministicTestEmbedder

REPO_ROOT = Path(__file__).resolve().parents[1]
TEST_DB_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://campushelp:campushelp@127.0.0.1:5433/campushelp",
)


class _TestClientResponseAdapter:
    def __init__(self, resp):
        self._resp = resp
        self.status_code = resp.status_code
        self.reason = resp.reason_phrase
        self.content = resp.content

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests

            err = requests.HTTPError(f"HTTP {self.status_code}")
            err.response = self  # type: ignore[assignment]
            raise err

    def json(self):
        return self._resp.json()


@pytest.fixture(scope="module")
def frontend_api_bridge():
    os.environ["DATABASE_URL"] = TEST_DB_URL
    os.environ["JWT_SECRET_KEY"] = "FrontendIntegrationSecretKey_Minimum32Chars_2026!"
    os.environ["CORS_ALLOW_ORIGINS"] = "http://localhost:8501"
    os.environ["MIN_EVIDENCE_SCORE"] = "0.20"
    get_settings.cache_clear()
    get_engine.cache_clear()

    app = create_app(Settings())
    from backend.api.v1 import deps

    app.dependency_overrides[deps.get_embedder] = lambda: DeterministicTestEmbedder()
    app.dependency_overrides[deps.get_chat_client] = lambda: DeterministicTestChat()

    factory = get_session_factory()
    with factory() as db:
        db.execute(
            text(
                "TRUNCATE TABLE audit_events, email_deliveries, review_decisions, "
                "agent_messages, agent_runs, enquiries, document_chunks, "
                "policy_documents, refresh_tokens, users, organizations RESTART IDENTITY CASCADE"
            )
        )
        org = Organization(slug="campus-ui", name="Campus UI University")
        db.add(org)
        db.flush()
        db.add(
            User(
                organization_id=org.id,
                email="staff@campus.edu",
                full_name="Dr. Staff",
                password_hash=hash_password("StaffPass123"),
                role="staff",
            )
        )
        db.commit()

    rate_limiter.reset()
    with TestClient(app) as tc:
        def _bridge_request(method: str, url: str, **kwargs):
            path = url.replace("http://localhost:8000", "")
            kwargs.pop("timeout", None)
            return _TestClientResponseAdapter(tc.request(method, path, **kwargs))

        def _bridge_get(url: str, **kwargs):
            return _bridge_request("GET", url, **kwargs)

        def _bridge_post(url: str, **kwargs):
            return _bridge_request("POST", url, **kwargs)

        with patch("frontend.api_client.requests.request", side_effect=_bridge_request), patch(
            "frontend.api_client.requests.get", side_effect=_bridge_get
        ), patch("frontend.api_client.requests.post", side_effect=_bridge_post):
            yield tc


def test_streamlit_end_to_end_student_and_staff_workflows(frontend_api_bridge) -> None:
    st.cache_data.clear()
    at = AppTest.from_file(str(REPO_ROOT / "streamlit_app.py"), default_timeout=25)
    at.run()
    assert not at.exception

    # 1. Sign in as seeded staff to ingest policy documents first
    at.text_input(key="login_org_slug").set_value("campus-ui")
    at.text_input(key="login_email").set_value("staff@campus.edu")
    at.text_input(key="login_password").set_value("StaffPass123")
    at.button(key="FormSubmitter:login_form-Sign in").click().run()
    assert not at.exception
    assert at.session_state["auth_user"]["role"] == "staff"

    # Navigate to Knowledge & Evidence and ingest active + draft policies
    at.button(key="nav_knowledge").click().run()
    assert not at.exception
    at.text_input(key="knowledge_search_input").set_value("attendance")
    at.button(key="knowledge_run_search").click().run()
    assert not at.exception

    # Sign out and register + login as student
    at.button(key="sidebar_sign_out").click().run()
    assert not at.exception
    assert "auth_access_token" not in at.session_state

    at.text_input(key="reg_org_slug").set_value("campus-ui")
    at.text_input(key="reg_full_name").set_value("Student One")
    at.text_input(key="reg_email").set_value("student1@campus.edu")
    at.text_input(key="reg_password").set_value("StudentPass123")
    at.button(key="FormSubmitter:register_form-Register student account").click().run()
    assert not at.exception
    assert any("Student account created" in s.value for s in at.success)

    # Ingest docs directly via TestClient so student query hits pgvector
    staff_login = frontend_api_bridge.post(
        "/api/v1/auth/login",
        json={"email": "staff@campus.edu", "password": "StaffPass123", "organization_slug": "campus-ui"},
    ).json()
    h_staff = {"Authorization": f"Bearer {staff_login['access_token']}"}
    frontend_api_bridge.post(
        "/api/v1/documents",
        headers=h_staff,
        json={
            "title": "Attendance Regulation",
            "source_filename": "attendance_active.md",
            "content": ATTENDANCE_ACTIVE_MD,
            "policy_domain": "attendance",
            "approval_status": "active",
        },
    )
    frontend_api_bridge.post(
        "/api/v1/documents",
        headers=h_staff,
        json={
            "title": "Attendance Draft Memo",
            "source_filename": "attendance_draft.md",
            "content": ATTENDANCE_DRAFT_CONFLICT_MD,
            "policy_domain": "attendance",
            "approval_status": "draft",
        },
    )

    # Login as student
    at.text_input(key="login_org_slug").set_value("campus-ui")
    at.text_input(key="login_email").set_value("student1@campus.edu")
    at.text_input(key="login_password").set_value("StudentPass123")
    at.button(key="FormSubmitter:login_form-Sign in").click().run()
    assert not at.exception
    assert at.session_state["auth_user"]["role"] == "student"

    # Submit conflicting attendance enquiry
    at.button(key="example_chip_0").click().run()
    at.button(key="FormSubmitter:student_enquiry_form-Submit enquiry").click().run()
    assert not at.exception
    last_enq = at.session_state["last_enquiry"]
    assert last_enq["conflict_detected"] is True
    assert last_enq["official_decision"] is False
    eid = str(last_enq["id"])

    # Check My Enquiries
    at.button(key="nav_history").click().run()
    assert not at.exception
    at.button(key=f"history_inspect_{eid}").click().run()
    assert not at.exception
    assert str(at.session_state["history_selected_record"]["id"]) == eid

    # Check Knowledge & Evidence vector search as student
    at.button(key="nav_knowledge").click().run()
    at.text_input(key="knowledge_search_input").set_value("minimum attendance")
    at.button(key="knowledge_run_search").click().run()
    assert not at.exception

    # Sign out, log in as staff, and approve enquiry via 2-step confirmation
    at.button(key="sidebar_sign_out").click().run()
    at.text_input(key="login_org_slug").set_value("campus-ui")
    at.text_input(key="login_email").set_value("staff@campus.edu")
    at.text_input(key="login_password").set_value("StaffPass123")
    at.button(key="FormSubmitter:login_form-Sign in").click().run()
    assert not at.exception
    assert at.session_state["active_page"] == "staff"

    at.text_input(key=f"staff_reason_{eid}").set_value("Confirmed 75% regulation REG-ATT-2026-01.")
    at.button(key=f"approve_init_{eid}").click().run()
    at.button(key=f"confirm_exec_approve_{eid}").click().run()
    assert not at.exception

    # Check IMAP verification button (returns not configured honestly)
    at.text_input(key="staff_verify_id_input").set_value(eid)
    at.button(key="staff_verify_email_btn").click().run()
    assert not at.exception
    assert at.session_state["staff_last_verify_result"]["imap_verified"] is False
