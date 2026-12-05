"""Argon2id password hashing, JWT token handling, and refresh token helpers."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from backend.core.config import Settings

_password_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
)


class TokenError(Exception):
    """Raised when an access token is invalid, expired, or malformed."""


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def create_access_token(
    *,
    user_id: str,
    organization_id: str,
    role: str,
    email: str,
    settings: Settings,
) -> tuple[str, int]:
    """Create a signed short-lived JWT access token and return (token, expires_in_seconds)."""
    now = datetime.now(timezone.utc)
    ttl_seconds = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    exp = now + timedelta(seconds=ttl_seconds)
    payload = {
        "sub": user_id,
        "org_id": organization_id,
        "role": role,
        "email": email,
        "type": "access",
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, ttl_seconds


def decode_access_token(token: str, settings: Settings) -> dict:
    """Decode and validate an access JWT."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["sub", "org_id", "role", "exp", "iat", "type"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("Access token has expired.") from exc
    except jwt.PyJWTError as exc:
        raise TokenError("Invalid access token.") from exc

    if payload.get("type") != "access":
        raise TokenError("Invalid token type.")
    return payload


def generate_refresh_token() -> str:
    """Generate a high-entropy opaque refresh token."""
    return secrets.token_urlsafe(48)


def hash_refresh_token(raw_token: str) -> str:
    """Hash an opaque refresh token using SHA-256 for safe persistence."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
