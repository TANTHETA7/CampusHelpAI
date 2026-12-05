"""Thread-safe sliding-window rate limiting."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


class SlidingWindowRateLimiter:
    """In-memory per-key sliding-window rate limiter."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window_seconds: float = 60.0) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(window_seconds - (now - bucket[0])) + 1)
                return False, retry_after
            bucket.append(now)
            return True, 0

    def reset(self) -> None:
        """Clear recorded request buckets (useful in test fixtures)."""
        with self._lock:
            self._hits.clear()


rate_limiter = SlidingWindowRateLimiter()


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Apply separate per-IP limits to auth endpoints vs general API routes."""

    def __init__(self, app, *, general_rpm: int, auth_rpm: int) -> None:
        super().__init__(app)
        self.general_rpm = general_rpm
        self.auth_rpm = auth_rpm

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path in {"/health", "/ready"}:
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        is_auth = path.startswith("/api/v1/auth/")
        bucket_name = "auth" if is_auth else "api"
        limit = self.auth_rpm if is_auth else self.general_rpm

        allowed, retry_after = rate_limiter.allow(f"{bucket_name}:{client_ip}", limit=limit)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please retry later."},
                headers={"Retry-After": str(retry_after)},
            )
        return await call_next(request)
