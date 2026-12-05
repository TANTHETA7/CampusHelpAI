"""Liveness and readiness probe routes."""

from __future__ import annotations

import httpx
from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from backend.core.config import Settings, get_settings
from backend.db.session import check_db_connection, get_db

router = APIRouter(tags=["Health"])


@router.get("/health")
def liveness() -> dict:
    return {"status": "ok", "service": "campushelp-api"}


@router.get("/ready")
def readiness(
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    db_ok, db_err = check_db_connection(db)

    ollama_ok = False
    ollama_err: str | None = None
    try:
        with httpx.Client(timeout=2.0) as client:
            r = client.get(f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/tags")
            ollama_ok = r.status_code == 200
            if not ollama_ok:
                ollama_err = f"HTTP {r.status_code}"
    except Exception as exc:
        ollama_err = str(exc)

    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {
        "status": "ready" if db_ok else "not_ready",
        "database": {"ok": db_ok, "error": db_err},
        "ollama": {"ok": ollama_ok, "error": ollama_err},
    }
