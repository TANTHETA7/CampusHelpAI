# Security Architecture

## Controls Implemented

1. **Password Security**: Passwords are hashed using **Argon2id** (`argon2-cffi`, memory cost `64 MiB`, time cost `2`, parallelism `2`). Plaintext passwords are never stored or logged.
2. **Token Lifecycle**:
   - Access tokens are short-lived **HS256 JWTs** (`ACCESS_TOKEN_EXPIRE_MINUTES=30`) carrying `sub`, `org_id`, `role`, `jti`, `iat`, `exp`, and `type="access"`.
   - Refresh tokens are 48-byte CSPRNG values stored only as **SHA-256 digests** (`refresh_tokens.token_hash`), rotated on `/auth/refresh`, and revoked on `/auth/logout`.
3. **Fail-Fast Configuration**: `backend/core/config.py` rejects missing, placeholder, or `< 32`-character `JWT_SECRET_KEY` values, non-PostgreSQL `DATABASE_URL` strings, and wildcard `*` entries in `CORS_ALLOW_ORIGINS`.
4. **Role-Based Access Control (RBAC) & Tenant Isolation**:
   - Public `/api/v1/auth/register` always creates `student` accounts. Staff and admin creation requires an `admin` token (`/api/v1/auth/users`) or operator CLI (`backend/cli.py`).
   - All repository queries filter by `organization_id`. Student endpoints (`GET /enquiries`, `GET /enquiries/{id}`) additionally scope by `student_id = current_user.id`.
5. **HTTP Hardening & Rate Limiting**:
   - `SecurityAndAuditMiddleware` sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, `Content-Security-Policy`, `X-Request-ID`, and `Cache-Control: no-store` on auth routes.
   - `RateLimitMiddleware` enforces sliding-window limits (`AUTH_RATE_LIMIT_PER_MINUTE` on `/api/v1/auth/*`, `RATE_LIMIT_REQUESTS_PER_MINUTE` on general routes).
6. **SQL Injection & Prompt Safety**:
   - All queries use parameterized SQLAlchemy 2.0 ORM/Core bindings.
   - `EnquiryClassifierAgent` screens inputs for prompt-injection phrases and forces mandatory human review when detected.
   - Unhandled exceptions return generic `500 Internal server error.` without exposing stack traces.
