"""Read-only Admin Oversight service: scoped Audit Log viewer & Jurisdiction rules (Day 12 Task 2).

Security Guarantees:
- Audit logs enforce fail-closed department/regional scoping aligned with `scope_service.py`.
- Recursively redacts sensitive keys and email/signed-URL string values from `summary_json`.
- Omits `actor_id` and raw `request_id` from serialized audit rows.
- Jurisdiction rule responses strictly omit internal `DepartmentJurisdiction.notes`.
- All queries use batched JOINs (zero N+1 queries) and portable SQLAlchemy syntax.
"""

from __future__ import annotations

import math
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import and_, false, func, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.core.errors import AppError
from app.core.security import AuthContext
from app.models.entities import (
    AdministrativeRegion,
    AuditLog,
    Department,
    DepartmentJurisdiction,
    IssueCategory,
    LocalBody,
)
from app.schemas.admin import (
    AuditLogEntryOut,
    AuditLogListOut,
    JurisdictionRuleListOut,
    JurisdictionRuleOut,
)
from app.services import scope_service

SENSITIVE_KEY_EXACT = frozenset({
    "email",
    "phone",
    "mobile",
    "full_name",
    "name",
    "citizen_name",
    "reporter_name",
    "address",
    "address_text",
    "password",
    "secret",
    "token",
    "access_token",
    "refresh_token",
    "api_key",
    "authorization",
    "cookie",
    "credential",
    "credentials",
    "description",
    "comment",
    "message",
    "message_text",
    "internal_note",
    "public_note",
    "remarks",
    "resolution_note",
    "notes",
    "storage_path",
    "storage_bucket",
    "signed_url",
    "latitude",
    "longitude",
    "exif_metadata",
    "request_headers",
    "request_body",
    "raw_request",
    "ip_address",
})

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_SIGNED_URL_MARKER = "/object/sign/"


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _sanitize_value(value: Any) -> Any:
    if isinstance(value, dict):
        return sanitize_audit_summary(value)
    if isinstance(value, list):
        return [_sanitize_value(item) for item in value]
    if isinstance(value, str):
        if _SIGNED_URL_MARKER in value or _EMAIL_RE.search(value):
            return "[REDACTED]"
        return value
    return value


def sanitize_audit_summary(summary: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Strip sensitive keys and redact email/signed-URL patterns recursively."""
    if not isinstance(summary, dict):
        return {}
    cleaned: dict[str, Any] = {}
    for key, val in summary.items():
        lower_key = str(key).lower()
        if lower_key in SENSITIVE_KEY_EXACT:
            cleaned[key] = "[REDACTED]"
        else:
            cleaned[key] = _sanitize_value(val)
    return cleaned


def _apply_audit_scope(
    db: Session,
    stmt,
    current_user: AuthContext,
):
    """Apply fail-closed `AuditLog` visibility scope reusing `scope_service` helpers."""
    if scope_service.is_platform_admin_only(current_user):
        return stmt

    clauses: list[ColumnElement[bool]] = []
    is_national = False

    for assignment in current_user.roles:
        role_code = assignment.get("role_code")
        dept_id: Optional[uuid.UUID] = assignment.get("department_id")
        reg_id: Optional[uuid.UUID] = assignment.get("region_id")

        if role_code in scope_service.NATIONAL_ADMIN_ROLES:
            if reg_id is None:
                is_national = True
            else:
                subtree = scope_service.expand_region_descendants(db, [reg_id])
                if subtree:
                    clauses.append(AuditLog.region_id.in_(subtree))
            continue

        if role_code in scope_service.REGIONAL_ADMIN_ROLES:
            if reg_id is None:
                continue
            subtree = scope_service.expand_region_descendants(db, [reg_id])
            if subtree:
                clauses.append(AuditLog.region_id.in_(subtree))
            continue

        if role_code in scope_service.DEPT_SCOPED_ROLES:
            if dept_id is None:
                continue
            if reg_id is not None:
                subtree = scope_service.expand_region_descendants(db, [reg_id])
                if not subtree:
                    continue
                clauses.append(
                    and_(
                        AuditLog.department_id == dept_id,
                        AuditLog.region_id.in_(subtree),
                    )
                )
            else:
                clauses.append(AuditLog.department_id == dept_id)

    if is_national:
        return stmt
    if not clauses:
        return stmt.where(false())
    return stmt.where(or_(*clauses))


def list_audit_logs(
    db: Session,
    current_user: AuthContext,
    *,
    page: int = 1,
    page_size: int = 20,
    action: Optional[str] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[uuid.UUID] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
) -> AuditLogListOut:
    """Return paginated, redacted, strictly scoped relational audit log entries."""
    norm_from = _ensure_utc(date_from) if date_from is not None else None
    norm_to = _ensure_utc(date_to) if date_to is not None else None

    if norm_from is not None and norm_to is not None and norm_from > norm_to:
        raise AppError(
            code="INVALID_DATE_RANGE",
            message="date_from must be earlier than or equal to date_to.",
            status_code=400,
        )

    base_stmt = (
        select(
            AuditLog,
            AdministrativeRegion.name_en,
            Department.name_en,
        )
        .outerjoin(AdministrativeRegion, AdministrativeRegion.id == AuditLog.region_id)
        .outerjoin(Department, Department.id == AuditLog.department_id)
    )
    count_stmt = select(func.count(AuditLog.id))

    base_stmt = _apply_audit_scope(db, base_stmt, current_user)
    count_stmt = _apply_audit_scope(db, count_stmt, current_user)

    if action:
        clean_action = action.strip()
        if clean_action:
            base_stmt = base_stmt.where(AuditLog.action == clean_action)
            count_stmt = count_stmt.where(AuditLog.action == clean_action)

    if entity_type:
        clean_entity = entity_type.strip()
        if clean_entity:
            base_stmt = base_stmt.where(AuditLog.entity_type == clean_entity)
            count_stmt = count_stmt.where(AuditLog.entity_type == clean_entity)

    if entity_id is not None:
        base_stmt = base_stmt.where(AuditLog.entity_id == entity_id)
        count_stmt = count_stmt.where(AuditLog.entity_id == entity_id)

    if norm_from is not None:
        base_stmt = base_stmt.where(AuditLog.created_at >= norm_from)
        count_stmt = count_stmt.where(AuditLog.created_at >= norm_from)

    if norm_to is not None:
        base_stmt = base_stmt.where(AuditLog.created_at <= norm_to)
        count_stmt = count_stmt.where(AuditLog.created_at <= norm_to)

    total = int(db.execute(count_stmt).scalar_one())
    offset = (page - 1) * page_size
    rows = db.execute(
        base_stmt.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .limit(page_size)
        .offset(offset)
    ).all()

    items = [
        AuditLogEntryOut(
            id=log.id,
            actor_role=log.actor_role,
            action=log.action,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            region_id=log.region_id,
            region_name=region_name,
            department_id=log.department_id,
            department_name=dept_name,
            summary=sanitize_audit_summary(log.summary_json),
            created_at=_ensure_utc(log.created_at),
        )
        for log, region_name, dept_name in rows
    ]
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return AuditLogListOut(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def list_jurisdiction_rules(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    is_active: Optional[bool] = None,
) -> JurisdictionRuleListOut:
    """Return paginated read-only routing rules (omits internal `notes`)."""
    base_stmt = (
        select(
            DepartmentJurisdiction,
            Department.code,
            Department.name_en,
            IssueCategory.code,
            IssueCategory.name_en,
            AdministrativeRegion.code,
            AdministrativeRegion.name_en,
            LocalBody.name_en,
        )
        .join(Department, Department.id == DepartmentJurisdiction.department_id)
        .join(IssueCategory, IssueCategory.id == DepartmentJurisdiction.category_id)
        .join(AdministrativeRegion, AdministrativeRegion.id == DepartmentJurisdiction.region_id)
        .outerjoin(LocalBody, LocalBody.id == DepartmentJurisdiction.local_body_id)
    )
    count_stmt = select(func.count(DepartmentJurisdiction.id))

    if is_active is not None:
        base_stmt = base_stmt.where(DepartmentJurisdiction.is_active.is_(is_active))
        count_stmt = count_stmt.where(DepartmentJurisdiction.is_active.is_(is_active))

    total = int(db.execute(count_stmt).scalar_one())
    offset = (page - 1) * page_size
    rows = db.execute(
        base_stmt.order_by(
            DepartmentJurisdiction.match_priority.desc(),
            AdministrativeRegion.code.asc(),
            IssueCategory.code.asc(),
            DepartmentJurisdiction.id.asc(),
        )
        .limit(page_size)
        .offset(offset)
    ).all()

    items = [
        JurisdictionRuleOut(
            id=rule.id,
            department_id=rule.department_id,
            department_code=dept_code,
            department_name=dept_name,
            category_id=rule.category_id,
            category_code=cat_code,
            category_name=cat_name,
            region_id=rule.region_id,
            region_code=reg_code,
            region_name=reg_name,
            local_body_id=rule.local_body_id,
            local_body_name=lb_name,
            asset_class=rule.asset_class,
            match_priority=rule.match_priority,
            is_active=rule.is_active,
            created_at=_ensure_utc(rule.created_at),
            updated_at=_ensure_utc(rule.updated_at),
        )
        for (rule, dept_code, dept_name, cat_code, cat_name, reg_code, reg_name, lb_name) in rows
    ]
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return JurisdictionRuleListOut(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )
