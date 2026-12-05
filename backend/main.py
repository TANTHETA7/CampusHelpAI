"""FastAPI application entry point for CampusHelpAI."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api.v1 import audit, auth, documents, enquiries, health, reviews
from backend.core.config import Settings, get_settings
from backend.core.logging import configure_logging
from backend.core.middleware import SecurityAndAuditMiddleware
from backend.core.rate_limit import RateLimitMiddleware

logger = logging.getLogger("campushelp.app")


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    configure_logging(cfg.LOG_LEVEL)

    app = FastAPI(
        title=cfg.APP_NAME,
        version=cfg.APP_VERSION,
        docs_url="/docs" if cfg.APP_ENV != "production" else None,
        redoc_url="/redoc" if cfg.APP_ENV != "production" else None,
    )

    app.add_middleware(SecurityAndAuditMiddleware)
    app.add_middleware(
        RateLimitMiddleware,
        general_rpm=cfg.RATE_LIMIT_REQUESTS_PER_MINUTE,
        auth_rpm=cfg.AUTH_RATE_LIMIT_PER_MINUTE,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID", "Idempotency-Key"],
    )

    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("unhandled_server_error", extra={"extra_fields": {"path": request.url.path}})
        return JSONResponse(status_code=500, content={"detail": "Internal server error."})

    app.include_router(health.router)
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(documents.router, prefix="/api/v1")
    app.include_router(enquiries.router, prefix="/api/v1")
    app.include_router(reviews.router, prefix="/api/v1")
    app.include_router(audit.router, prefix="/api/v1")

    return app


app = create_app()
