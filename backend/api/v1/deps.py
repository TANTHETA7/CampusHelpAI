"""FastAPI authentication, RBAC, tenant, and AI provider dependencies."""

from __future__ import annotations

from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.agents.llm_client import ChatProvider, OllamaChatClient
from backend.core.config import Settings, get_settings
from backend.core.security import TokenError, decode_access_token
from backend.db.session import get_db
from backend.models.entities import User
from backend.rag.embeddings import EmbeddingProvider, OllamaEmbeddingClient
from backend.repositories.auth_repo import AuthRepository

_bearer_scheme = HTTPBearer(auto_error=False)


def get_client_ip(request: Request) -> str:
    return request.client.host if request.client else "-"


def get_embedder(settings: Settings = Depends(get_settings)) -> EmbeddingProvider:
    return OllamaEmbeddingClient(
        base_url=settings.OLLAMA_BASE_URL,
        model=settings.OLLAMA_EMBED_MODEL,
        expected_dim=settings.EMBEDDING_DIM,
        timeout_seconds=settings.EMBED_TIMEOUT_SECONDS,
    )


def get_chat_client(settings: Settings = Depends(get_settings)) -> ChatProvider:
    return OllamaChatClient(
        base_url=settings.OLLAMA_BASE_URL,
        model=settings.OLLAMA_CHAT_MODEL,
        timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_access_token(credentials.credentials, settings)
        user_id = UUID(str(payload["sub"]))
        org_id = UUID(str(payload["org_id"]))
    except (TokenError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = AuthRepository(db).get_user_by_id(user_id)
    if user is None or not user.is_active or user.organization_id != org_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user is inactive or unavailable.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_roles(*allowed_roles: str):
    """Dependency factory enforcing RBAC role membership."""

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this action.",
            )
        return current_user

    return _checker
