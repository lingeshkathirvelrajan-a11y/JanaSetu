"""Business logic service for Government Operations Portal APIs (Day 8 Task 2)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import AuthContext
from app.models.entities import (
    AdministrativeRegion,
    CivicIssue,
    Department,
    IssueCategory,
    IssueLocation,
    UserProfile,
)
from app.repositories import issue_repository
from app.schemas.gov import (
    GovIssueDetailOut,
    GovIssueListOut,
    GovIssueLocationOut,
    GovIssueSummaryOut,
    GovStatusUpdateOut,
    GovStatusUpdateRequest,
    GovTimelineEntryOut,
    GovTimelineOut,
)
from app.schemas.issue import (
    AttachmentSignedUrlOut,
    CitizenAttachmentListOut,
    CitizenAttachmentSummaryOut,
)
from app.services import issue_state_service, scope_service, storage_service


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_gov_issues(
    db: Session,
    current_user: AuthContext,
    *,
    status: Optional[str] = None,
    priority: Optional[str] = None,
    category_id: Optional[uuid.UUID] = None,
    region_id: Optional[uuid.UUID] = None,
    department_id: Optional[uuid.UUID] = None,
    assigned_to_me: bool = False,
    unassigned: bool = False,
    search: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
) -> GovIssueListOut:
    """List issues strictly filtered inside SQL by the caller's authorized scope."""
    safe_limit = max(1, min(limit, 100))
    safe_offset = max(0, offset)
    scope = scope_service.resolve_gov_issue_scope(db, current_user)
    is_redacted = scope.is_platform_admin_only

    requested_region_subtree = scope_service.validate_requested_filters(
        db,
        scope,
        department_id=department_id,
        region_id=region_id,
    )

    conditions = []
    if status:
        conditions.append(CivicIssue.status == status)
    if priority:
        conditions.append(CivicIssue.priority_level == priority)
    if category_id is not None:
        conditions.append(CivicIssue.category_id == category_id)
    if department_id is not None:
        conditions.append(CivicIssue.current_department_id == department_id)
    if requested_region_subtree is not None:
        if not requested_region_subtree:
            return GovIssueListOut(items=[], total=0, limit=safe_limit, offset=safe_offset)
        conditions.append(CivicIssue.region_id.in_(requested_region_subtree))
    if assigned_to_me:
        conditions.append(CivicIssue.assigned_operator_id == current_user.user_id)
    if unassigned:
        conditions.append(CivicIssue.current_department_id.is_(None))
    if search and search.strip():
        pattern = f"%{_escape_like(search.strip())}%"
        conditions.append(
            or_(
                CivicIssue.reference_code.ilike(pattern, escape="\\"),
                CivicIssue.title.ilike(pattern, escape="\\"),
            )
        )

    count_stmt = scope_service.apply_issue_scope(select(func.count(CivicIssue.id)), scope)
    if conditions:
        count_stmt = count_stmt.where(*conditions)
    total = int(db.execute(count_stmt).scalar_one())

    stmt = (
        select(CivicIssue, IssueCategory, AdministrativeRegion, Department, UserProfile)
        .join(IssueCategory, IssueCategory.id == CivicIssue.category_id)
        .join(AdministrativeRegion, AdministrativeRegion.id == CivicIssue.region_id)
        .outerjoin(Department, Department.id == CivicIssue.current_department_id)
        .outerjoin(UserProfile, UserProfile.user_id == CivicIssue.assigned_operator_id)
    )
    stmt = scope_service.apply_issue_scope(stmt, scope)
    if conditions:
        stmt = stmt.where(*conditions)

    stmt = (
        stmt.order_by(CivicIssue.priority_score.desc(), CivicIssue.submitted_at.desc())
        .limit(safe_limit)
        .offset(safe_offset)
    )
    rows = db.execute(stmt).all()

    items = [
        GovIssueSummaryOut(
            id=issue.id,
            reference_code=issue.reference_code,
            title=issue.title,
            status=issue.status,
            priority_level=issue.priority_level,
            priority_score=float(issue.priority_score),
            safety_hazard_flag=issue.safety_hazard_flag,
            category_id=cat.id,
            category_code=cat.code,
            category_name=cat.name_en,
            region_id=reg.id,
            region_name=reg.name_en,
            department_id=dept.id if dept else None,
            department_name=dept.name_en if dept else None,
            assigned_operator_id=None if is_redacted else issue.assigned_operator_id,
            assigned_operator_name=None if is_redacted else (op_profile.full_name if op_profile else None),
            is_demo_data=issue.is_demo_data,
            is_redacted=is_redacted,
            submitted_at=_ensure_utc(issue.submitted_at),
            updated_at=_ensure_utc(issue.updated_at),
        )
        for issue, cat, reg, dept, op_profile in rows
    ]
    return GovIssueListOut(items=items, total=total, limit=safe_limit, offset=safe_offset)


def get_gov_issue_detail(
    db: Session,
    issue_id: uuid.UUID,
    current_user: AuthContext,
) -> GovIssueDetailOut:
    scope = scope_service.resolve_gov_issue_scope(db, current_user)
    is_redacted = scope.is_platform_admin_only

    stmt = (
        select(CivicIssue, IssueLocation, IssueCategory, AdministrativeRegion, Department, UserProfile)
        .join(IssueLocation, IssueLocation.issue_id == CivicIssue.id)
        .join(IssueCategory, IssueCategory.id == CivicIssue.category_id)
        .join(AdministrativeRegion, AdministrativeRegion.id == CivicIssue.region_id)
        .outerjoin(Department, Department.id == CivicIssue.current_department_id)
        .outerjoin(UserProfile, UserProfile.user_id == CivicIssue.assigned_operator_id)
        .where(CivicIssue.id == issue_id)
    )
    stmt = scope_service.apply_issue_scope(stmt, scope)
    row = db.execute(stmt).first()
    if row is None:
        raise AppError(code="NOT_FOUND", message="Civic issue not found.", status_code=404)

    issue, loc, cat, reg, dept, op_profile = row

    if is_redacted:
        location_out = GovIssueLocationOut(
            latitude=None,
            longitude=None,
            public_lat=float(loc.public_lat),
            public_lng=float(loc.public_lng),
            address_text=None,
            landmark_text=None,
            ward_label=None,
            location_source=loc.location_source,
        )
        description = "[Redacted for technical governance role — operational department access required.]"
    else:
        location_out = GovIssueLocationOut(
            latitude=float(loc.latitude),
            longitude=float(loc.longitude),
            public_lat=float(loc.public_lat),
            public_lng=float(loc.public_lng),
            address_text=loc.address_text,
            landmark_text=loc.landmark_text,
            ward_label=loc.ward_label,
            location_source=loc.location_source,
        )
        description = issue.description

    return GovIssueDetailOut(
        id=issue.id,
        reference_code=issue.reference_code,
        title=issue.title,
        description=description,
        status=issue.status,
        priority_level=issue.priority_level,
        priority_score=float(issue.priority_score),
        priority_breakdown=issue.priority_breakdown or {},
        safety_hazard_flag=issue.safety_hazard_flag,
        category_id=cat.id,
        category_code=cat.code,
        category_name=cat.name_en,
        region_id=reg.id,
        region_name=reg.name_en,
        department_id=dept.id if dept else None,
        department_name=dept.name_en if dept else None,
        assigned_operator_id=None if is_redacted else issue.assigned_operator_id,
        assigned_operator_name=None if is_redacted else (op_profile.full_name if op_profile else None),
        asset_class_hint=issue.asset_class_hint,
        routing_explanation=issue.routing_explanation,
        duplicate_of_issue_id=issue.duplicate_of_issue_id,
        is_demo_data=issue.is_demo_data,
        is_redacted=is_redacted,
        location=location_out,
        submitted_at=_ensure_utc(issue.submitted_at),
        resolved_at=_ensure_utc(issue.resolved_at),
        closed_at=_ensure_utc(issue.closed_at),
        created_at=_ensure_utc(issue.created_at),
        updated_at=_ensure_utc(issue.updated_at),
    )


def get_gov_issue_timeline(
    db: Session,
    issue_id: uuid.UUID,
    current_user: AuthContext,
) -> GovTimelineOut:
    scope = scope_service.resolve_gov_issue_scope(db, current_user)
    issue = scope_service.get_scoped_issue_or_404(db, issue_id, scope)
    include_internal = scope_service.can_view_internal_notes(current_user)

    rows = issue_repository.list_status_history_for_issue(db, issue.id)
    items = [
        GovTimelineEntryOut(
            id=row.id,
            from_status=row.from_status,
            to_status=row.to_status,
            public_note=row.public_note,
            internal_note=row.internal_note if include_internal else None,
            created_at=_ensure_utc(row.created_at),
        )
        for row in rows
    ]
    return GovTimelineOut(issue_id=issue.id, items=items)


def list_gov_issue_attachments(
    db: Session,
    issue_id: uuid.UUID,
    current_user: AuthContext,
) -> CitizenAttachmentListOut:
    if not scope_service.can_view_private_evidence(current_user):
        raise AppError(
            code="FORBIDDEN_EVIDENCE_ACCESS",
            message="Your role is not authorized to access individual private citizen evidence.",
            status_code=403,
        )

    scope = scope_service.resolve_gov_issue_scope(db, current_user)
    issue = scope_service.get_scoped_issue_or_404(db, issue_id, scope)
    rows = issue_repository.list_attachments_for_issue(db, issue.id)
    items = [
        CitizenAttachmentSummaryOut(
            id=row.id,
            issue_id=row.issue_id,
            mime_type=row.mime_type,
            file_size_bytes=row.file_size_bytes,
            sha256_hash=row.sha256_hash,
            width_px=row.width_px,
            height_px=row.height_px,
            exif_available=bool(isinstance(row.exif_metadata, dict) and row.exif_metadata.get("exif_present")),
            exif_metadata=row.exif_metadata,
            is_public_permitted=row.is_public_permitted,
            created_at=_ensure_utc(row.created_at),
        )
        for row in rows
    ]
    return CitizenAttachmentListOut(issue_id=issue.id, items=items)


def get_gov_attachment_signed_url(
    db: Session,
    issue_id: uuid.UUID,
    attachment_id: uuid.UUID,
    current_user: AuthContext,
) -> AttachmentSignedUrlOut:
    if not scope_service.can_view_private_evidence(current_user):
        raise AppError(
            code="FORBIDDEN_EVIDENCE_ACCESS",
            message="Your role is not authorized to access individual private citizen evidence.",
            status_code=403,
        )

    scope = scope_service.resolve_gov_issue_scope(db, current_user)
    issue = scope_service.get_scoped_issue_or_404(db, issue_id, scope)
    attachment = issue_repository.get_attachment_for_issue(db, issue.id, attachment_id)
    settings = get_settings()

    if attachment is None or attachment.storage_bucket != settings.storage_bucket_private:
        raise AppError(
            code="NOT_FOUND",
            message="Evidence attachment not found.",
            status_code=404,
        )

    signed_url, expires_in = storage_service.create_signed_download_url(
        bucket=attachment.storage_bucket,
        object_path=attachment.storage_path,
        expires_in_seconds=storage_service.DEFAULT_SIGNED_URL_EXPIRES_SECONDS,
    )
    return AttachmentSignedUrlOut(
        attachment_id=attachment.id,
        issue_id=issue.id,
        signed_url=signed_url,
        expires_in_seconds=expires_in,
        mime_type=attachment.mime_type,
    )


def update_gov_issue_status(
    db: Session,
    issue_id: uuid.UUID,
    payload: GovStatusUpdateRequest,
    current_user: AuthContext,
) -> GovStatusUpdateOut:
    scope = scope_service.resolve_gov_issue_scope(db, current_user)
    issue = scope_service.get_scoped_issue_or_404(db, issue_id, scope)

    updated_issue, history = issue_state_service.transition_issue_status(
        db,
        issue=issue,
        to_status=payload.to_status,
        current_user=current_user,
        public_note=payload.public_note,
        internal_note=payload.internal_note,
    )
    return GovStatusUpdateOut(
        issue_id=updated_issue.id,
        reference_code=updated_issue.reference_code,
        from_status=history.from_status,
        to_status=history.to_status,
        public_note=history.public_note,
        internal_note=history.internal_note if scope_service.can_view_internal_notes(current_user) else None,
        updated_at=_ensure_utc(updated_issue.updated_at),
    )
