"""Security hardening tests: SQLi resistance, rate limiting, CORS, validation, and RBAC."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from backend.core.config import Settings, get_settings
from backend.core.rate_limit import rate_limiter
from backend.db.session import get_engine, get_session_factory
from backend.main import create_app
from tests.test_db_api_integration import DeterministicTestChat, DeterministicTestEmbedder

TEST_DB_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://campushelp:campushelp@127.0.0.1:5433/campushelp",
)


@pytest.fixture(scope="module")
def sec_client():
    os.environ["DATABASE_URL"] = TEST_DB_URL
    os.environ["JWT_SECRET_KEY"] = "SecurityHardeningSecretKey_Minimum32Chars_2026!"
    os.environ["CORS_ALLOW_ORIGINS"] = "http://localhost:8501"
    os.environ["AUTH_RATE_LIMIT_PER_MINUTE"] = "4"
    os.environ["RATE_LIMIT_REQUESTS_PER_MINUTE"] = "50"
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
        db.commit()

    rate_limiter.reset()
    with TestClient(app) as tc:
        yield tc


def test_cors_allows_configured_origin_and_blocks_unknown_origin(sec_client: TestClient) -> None:
    allowed = sec_client.options(
        "/api/v1/auth/login",
        headers={"Origin": "http://localhost:8501", "Access-Control-Request-Method": "POST"},
    )
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:8501"

    disallowed = sec_client.options(
        "/api/v1/auth/login",
        headers={"Origin": "https://evil.example.net", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in disallowed.headers


def test_expired_jwt_and_input_validation_and_sqli_payloads(sec_client: TestClient) -> None:
    rate_limiter.reset()
    sec_client.post(
        "/api/v1/auth/register",
        json={
            "email": "sec@demo.edu",
            "password": "SecPassword123",
            "full_name": "Sec Student",
            "organization_slug": "sec-org",
        },
    )
    login = sec_client.post(
        "/api/v1/auth/login",
        json={"email": "sec@demo.edu", "password": "SecPassword123", "organization_slug": "sec-org"},
    ).json()
    headers = {"Authorization": f"Bearer {login['access_token']}"}

    # Expired token rejected
    cfg = get_settings()
    expired_tok = jwt.encode(
        {
            "sub": login["user"]["id"],
            "org_id": login["user"]["organization_id"],
            "role": "student",
            "email": "sec@demo.edu",
            "type": "access",
            "iat": int((datetime.now(timezone.utc) - timedelta(hours=2)).timestamp()),
            "exp": int((datetime.now(timezone.utc) - timedelta(hours=1)).timestamp()),
        },
        cfg.JWT_SECRET_KEY,
        algorithm=cfg.JWT_ALGORITHM,
    )
    assert sec_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_tok}"}).status_code == 401

    # Validation checks
    assert sec_client.post("/api/v1/enquiries", headers=headers, json={"question": "hi"}).status_code == 422
    assert sec_client.get("/api/v1/enquiries/not-a-uuid", headers=headers).status_code == 422

    # SQL injection strings handled safely via parameterized SQLAlchemy queries
    sqli = "attendance'; DROP TABLE enquiries; --"
    r_sqli = sec_client.post("/api/v1/enquiries", headers=headers, json={"question": sqli})
    assert r_sqli.status_code == 201
    r_search = sec_client.get("/api/v1/enquiries", headers=headers, params={"search": "' OR '1'='1"})
    assert r_search.status_code == 200
    assert r_search.json() == []

    # Student cannot invoke admin user creation
    r_admin = sec_client.post(
        "/api/v1/auth/users",
        headers=headers,
        json={"email": "x@demo.edu", "password": "Password123", "full_name": "X", "role": "staff"},
    )
    assert r_admin.status_code == 403


def test_auth_rate_limiter_enforces_429_with_retry_after(sec_client: TestClient) -> None:
    rate_limiter.reset()
    statuses = []
    for _ in range(5):
        resp = sec_client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@demo.edu", "password": "WrongPassword1", "organization_slug": "sec-org"},
        )
        statuses.append((resp.status_code, resp.headers.get("retry-after")))

    assert statuses[-1][0] == 429
    assert statuses[-1][1] is not None
