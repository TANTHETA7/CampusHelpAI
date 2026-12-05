"""Unit tests for configuration validation, Argon2id hashing, and JWT/refresh security."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from backend.core.config import Settings
from backend.core.security import (
    TokenError,
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)


def _valid_env(**overrides) -> dict:
    base = {
        "DATABASE_URL": "postgresql+psycopg://campushelp:campushelp@localhost:5432/campushelp",
        "JWT_SECRET_KEY": "A" * 40,
        "CORS_ALLOW_ORIGINS": "http://localhost:8501",
    }
    base.update(overrides)
    return base


def test_settings_rejects_missing_or_weak_jwt_secret() -> None:
    with pytest.raises(ValidationError):
        Settings(**_valid_env(JWT_SECRET_KEY="short"))

    with pytest.raises(ValidationError):
        Settings(**_valid_env(JWT_SECRET_KEY="changeme"))


def test_settings_rejects_non_postgresql_url_and_wildcard_cors() -> None:
    with pytest.raises(ValidationError):
        Settings(**_valid_env(DATABASE_URL="sqlite:///./local.db"))

    with pytest.raises(ValidationError):
        Settings(**_valid_env(CORS_ALLOW_ORIGINS="*"))


def test_argon2_password_hashing_and_verification() -> None:
    hashed = hash_password("CampusPass2026!")
    assert hashed != "CampusPass2026!"
    assert hashed.startswith("$argon2id$")
    assert verify_password("CampusPass2026!", hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


def test_jwt_access_token_roundtrip_and_tamper_rejection() -> None:
    settings = Settings(**_valid_env())
    token, ttl = create_access_token(
        user_id="11111111-1111-1111-1111-111111111111",
        organization_id="22222222-2222-2222-2222-222222222222",
        role="student",
        email="student@northbridge.edu",
        settings=settings,
    )
    assert ttl == settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    payload = decode_access_token(token, settings)
    assert payload["sub"] == "11111111-1111-1111-1111-111111111111"
    assert payload["role"] == "student"

    other_settings = Settings(**_valid_env(JWT_SECRET_KEY="B" * 40))
    with pytest.raises(TokenError):
        decode_access_token(token, other_settings)


def test_refresh_token_hashing_is_deterministic_and_non_plaintext() -> None:
    raw = generate_refresh_token()
    assert len(raw) >= 32
    digest = hash_refresh_token(raw)
    assert digest != raw
    assert len(digest) == 64
    assert hash_refresh_token(raw) == digest
