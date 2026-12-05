"""Authentication, RBAC, and tenant onboarding services."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.core.config import Settings
from backend.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from backend.models.entities import Organization, User
from backend.repositories.auth_repo import AuthRepository
from backend.repositories.enquiry_repo import EnquiryRepository
from backend.schemas.api import (
    CreateStaffUserRequest,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)


def _to_user_response(user: User, org: Organization) -> UserResponse:
    return UserResponse(
        id=user.id,
        organization_id=user.organization_id,
        organization_slug=org.slug,
        email=user.email,
        full_name=user.full_name,
        role=user.role,  # type: ignore[arg-type]
        is_active=user.is_active,
        created_at=user.created_at,
    )


class AuthService:
    """Handles student registration, staff creation, login, and refresh token rotation."""

    def __init__(self, db: Session, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self.auth_repo = AuthRepository(db)
        self.audit_repo = EnquiryRepository(db)

    def register_student(self, req: RegisterRequest, *, ip_address: str) -> UserResponse:
        org = self.auth_repo.get_organization_by_slug(req.organization_slug)
        if org is None:
            org = self.auth_repo.create_organization(
                slug=req.organization_slug,
                name=req.organization_name or req.organization_slug.replace("-", " ").title(),
            )
        elif not org.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Organization is inactive.")

        existing = self.auth_repo.get_user_by_email(organization_id=org.id, email=req.email)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists in the organization.",
            )

        user = self.auth_repo.create_user(
            organization_id=org.id,
            email=req.email,
            full_name=req.full_name.strip(),
            password_hash=hash_password(req.password),
            role="student",
        )
        self.audit_repo.append_audit_event(
            organization_id=org.id,
            actor_user_id=user.id,
            actor_role=user.role,
            action="user.registered",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=ip_address,
            metadata_json={"email": user.email},
        )
        self.db.commit()
        return _to_user_response(user, org)

    def create_user_by_admin(
        self,
        *,
        admin_user: User,
        req: CreateStaffUserRequest,
        ip_address: str,
    ) -> UserResponse:
        org = self.auth_repo.get_organization_by_id(admin_user.organization_id)
        if org is None or not org.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Organization unavailable.")

        existing = self.auth_repo.get_user_by_email(organization_id=org.id, email=req.email)
        if existing is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User already exists.")

        user = self.auth_repo.create_user(
            organization_id=org.id,
            email=req.email,
            full_name=req.full_name.strip(),
            password_hash=hash_password(req.password),
            role=req.role,
        )
        self.audit_repo.append_audit_event(
            organization_id=org.id,
            actor_user_id=admin_user.id,
            actor_role=admin_user.role,
            action="user.created_by_admin",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=ip_address,
            metadata_json={"role": req.role, "email": user.email},
        )
        self.db.commit()
        return _to_user_response(user, org)

    def login(self, req: LoginRequest, *, ip_address: str) -> TokenResponse:
        org = self.auth_repo.get_organization_by_slug(req.organization_slug)
        if org is None or not org.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")

        user = self.auth_repo.get_user_by_email(organization_id=org.id, email=req.email)
        if user is None or not user.is_active or not verify_password(req.password, user.password_hash):
            if org is not None:
                self.audit_repo.append_audit_event(
                    organization_id=org.id,
                    actor_user_id=user.id if user else None,
                    actor_role=user.role if user else "anonymous",
                    action="user.login_failed",
                    resource_type="auth",
                    resource_id=req.email.lower(),
                    ip_address=ip_address,
                )
                self.db.commit()
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")

        access_token, expires_in = create_access_token(
            user_id=str(user.id),
            organization_id=str(org.id),
            role=user.role,
            email=user.email,
            settings=self.settings,
        )
        raw_refresh = generate_refresh_token()
        self.auth_repo.store_refresh_token(
            user_id=user.id,
            token_hash=hash_refresh_token(raw_refresh),
            expires_at=datetime.now(timezone.utc) + timedelta(days=self.settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
        self.audit_repo.append_audit_event(
            organization_id=org.id,
            actor_user_id=user.id,
            actor_role=user.role,
            action="user.login",
            resource_type="auth",
            resource_id=str(user.id),
            ip_address=ip_address,
        )
        self.db.commit()

        return TokenResponse(
            access_token=access_token,
            refresh_token=raw_refresh,
            expires_in=expires_in,
            user=_to_user_response(user, org),
        )

    def refresh(self, raw_refresh_token: str, *, ip_address: str) -> TokenResponse:
        token_hash = hash_refresh_token(raw_refresh_token)
        stored = self.auth_repo.get_active_refresh_token(token_hash)
        if stored is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token.")

        user = self.auth_repo.get_user_by_id(stored.user_id)
        if user is None or not user.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive.")

        org = self.auth_repo.get_organization_by_id(user.organization_id)
        if org is None or not org.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Organization inactive.")

        self.auth_repo.revoke_refresh_token(token_hash)
        new_refresh = generate_refresh_token()
        self.auth_repo.store_refresh_token(
            user_id=user.id,
            token_hash=hash_refresh_token(new_refresh),
            expires_at=datetime.now(timezone.utc) + timedelta(days=self.settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
        access_token, expires_in = create_access_token(
            user_id=str(user.id),
            organization_id=str(org.id),
            role=user.role,
            email=user.email,
            settings=self.settings,
        )
        self.audit_repo.append_audit_event(
            organization_id=org.id,
            actor_user_id=user.id,
            actor_role=user.role,
            action="user.token_refreshed",
            resource_type="auth",
            resource_id=str(user.id),
            ip_address=ip_address,
        )
        self.db.commit()

        return TokenResponse(
            access_token=access_token,
            refresh_token=new_refresh,
            expires_in=expires_in,
            user=_to_user_response(user, org),
        )

    def logout(self, *, raw_refresh_token: str, user: User, ip_address: str) -> None:
        self.auth_repo.revoke_refresh_token(hash_refresh_token(raw_refresh_token))
        self.audit_repo.append_audit_event(
            organization_id=user.organization_id,
            actor_user_id=user.id,
            actor_role=user.role,
            action="user.logout",
            resource_type="auth",
            resource_id=str(user.id),
            ip_address=ip_address,
        )
        self.db.commit()

    def get_user_profile(self, user_id: UUID) -> UserResponse:
        user = self.auth_repo.get_user_by_id(user_id)
        if user is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
        org = self.auth_repo.get_organization_by_id(user.organization_id)
        if org is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found.")
        return _to_user_response(user, org)
