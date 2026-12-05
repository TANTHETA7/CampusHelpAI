"""Repository operations for organizations, users, and refresh tokens."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models.entities import Organization, RefreshToken, User


class AuthRepository:
    """Parameterized SQLAlchemy queries for identity and tenant entities."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_organization_by_slug(self, slug: str) -> Organization | None:
        return self.db.scalar(select(Organization).where(Organization.slug == slug))

    def get_organization_by_id(self, org_id: UUID) -> Organization | None:
        return self.db.scalar(select(Organization).where(Organization.id == org_id))

    def create_organization(self, *, slug: str, name: str) -> Organization:
        org = Organization(slug=slug, name=name)
        self.db.add(org)
        self.db.flush()
        return org

    def get_user_by_email(self, *, organization_id: UUID, email: str) -> User | None:
        return self.db.scalar(
            select(User).where(
                User.organization_id == organization_id,
                User.email == email.lower(),
            )
        )

    def get_user_by_id(self, user_id: UUID) -> User | None:
        return self.db.scalar(select(User).where(User.id == user_id))

    def create_user(
        self,
        *,
        organization_id: UUID,
        email: str,
        full_name: str,
        password_hash: str,
        role: str,
    ) -> User:
        user = User(
            organization_id=organization_id,
            email=email.lower(),
            full_name=full_name,
            password_hash=password_hash,
            role=role,
        )
        self.db.add(user)
        self.db.flush()
        return user

    def store_refresh_token(
        self,
        *,
        user_id: UUID,
        token_hash: str,
        expires_at: datetime,
    ) -> RefreshToken:
        record = RefreshToken(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        self.db.add(record)
        self.db.flush()
        return record

    def get_active_refresh_token(self, token_hash: str) -> RefreshToken | None:
        now = datetime.now(timezone.utc)
        return self.db.scalar(
            select(RefreshToken).where(
                RefreshToken.token_hash == token_hash,
                RefreshToken.revoked_at.is_(None),
                RefreshToken.expires_at > now,
            )
        )

    def revoke_refresh_token(self, token_hash: str) -> bool:
        record = self.db.scalar(
            select(RefreshToken).where(
                RefreshToken.token_hash == token_hash,
                RefreshToken.revoked_at.is_(None),
            )
        )
        if not record:
            return False
        record.revoked_at = datetime.now(timezone.utc)
        self.db.flush()
        return True
