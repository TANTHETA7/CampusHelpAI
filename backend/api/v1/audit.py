"""Immutable audit log query routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.api.v1.deps import require_roles
from backend.db.session import get_db
from backend.models.entities import User
from backend.repositories.enquiry_repo import EnquiryRepository
from backend.schemas.api import AuditEventResponse

router = APIRouter(prefix="/audit", tags=["Audit"])


@router.get("", response_model=list[AuditEventResponse])
def list_audit_events(
    resource_type: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    staff_user: User = Depends(require_roles("staff", "admin")),
    db: Session = Depends(get_db),
) -> list[AuditEventResponse]:
    events = EnquiryRepository(db).list_audit_events(
        organization_id=staff_user.organization_id,
        resource_type=resource_type,
        limit=limit,
        offset=offset,
    )
    return [
        AuditEventResponse(
            id=e.id,
            organization_id=e.organization_id,
            actor_user_id=e.actor_user_id,
            actor_role=e.actor_role,
            action=e.action,
            resource_type=e.resource_type,
            resource_id=e.resource_id,
            ip_address=e.ip_address,
            metadata_json=e.metadata_json,
            created_at=e.created_at,
        )
        for e in events
    ]
