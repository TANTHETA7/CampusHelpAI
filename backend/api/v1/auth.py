"""Authentication and RBAC user management routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.api.v1.deps import get_client_ip, get_current_user, require_roles
from backend.core.config import Settings, get_settings
from backend.db.session import get_db
from backend.models.entities import User
from backend.schemas.api import (
    CreateStaffUserRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from backend.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register_student(
    body: RegisterRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    ip: str = Depends(get_client_ip),
) -> UserResponse:
    return AuthService(db, settings).register_student(body, ip_address=ip)


@router.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_org_user(
    body: CreateStaffUserRequest,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    ip: str = Depends(get_client_ip),
) -> UserResponse:
    return AuthService(db, settings).create_user_by_admin(
        admin_user=admin_user,
        req=body,
        ip_address=ip,
    )


@router.post("/login", response_model=TokenResponse)
def login(
    body: LoginRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    ip: str = Depends(get_client_ip),
) -> TokenResponse:
    return AuthService(db, settings).login(body, ip_address=ip)


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(
    body: RefreshRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    ip: str = Depends(get_client_ip),
) -> TokenResponse:
    return AuthService(db, settings).refresh(body.refresh_token, ip_address=ip)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    body: LogoutRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    ip: str = Depends(get_client_ip),
) -> None:
    AuthService(db, settings).logout(raw_refresh_token=body.refresh_token, user=current_user, ip_address=ip)


@router.get("/me", response_model=UserResponse)
def me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UserResponse:
    return AuthService(db, settings).get_user_profile(current_user.id)
