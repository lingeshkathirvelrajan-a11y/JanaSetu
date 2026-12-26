"""Read-only Admin Oversight endpoints: Audit Log Viewer & Jurisdiction Rules (Day 12 Task 2)."""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import AuthContext, require_permission, require_roles
from app.schemas.admin import AuditLogListOut, JurisdictionRuleListOut
from app.services import admin_service

router = APIRouter(prefix="/admin", tags=["Admin Oversight"])


@router.get(
    "/audit-logs",
    response_model=AuditLogListOut,
    summary="List paginated, redacted, strictly scoped relational audit logs",
)
def get_audit_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    action: Optional[str] = Query(default=None, max_length=80),
    entity_type: Optional[str] = Query(default=None, max_length=50),
    entity_id: Optional[UUID] = Query(default=None),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    current_user: AuthContext = Depends(require_permission("audit:view_scoped")),
    db: Session = Depends(get_db),
) -> AuditLogListOut:
    return admin_service.list_audit_logs(
        db,
        current_user,
        page=page,
        page_size=page_size,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        date_from=date_from,
        date_to=date_to,
    )


@router.get(
    "/jurisdictions",
    response_model=JurisdictionRuleListOut,
    summary="List read-only jurisdiction routing rules (internal notes omitted)",
)
def get_jurisdictions(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    is_active: Optional[bool] = Query(default=None),
    _current_user: AuthContext = Depends(
        require_roles(["district_admin", "state_admin", "central_admin", "platform_admin"])
    ),
    db: Session = Depends(get_db),
) -> JurisdictionRuleListOut:
    return admin_service.list_jurisdiction_rules(
        db,
        page=page,
        page_size=page_size,
        is_active=is_active,
    )
