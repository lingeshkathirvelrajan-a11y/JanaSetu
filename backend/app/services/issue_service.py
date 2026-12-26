"""Business logic service for citizen civic issue reporting (Day 5 backend foundation)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import AuthContext
from app.models.entities import (
    AdministrativeRegion,
    AuditLog,
    CivicIssue,
    Department,
    IssueAssignment,
    IssueAttachment,
    IssueCategory,
    IssueCommunication,
    IssueLocation,
    IssueStatusHistory,
)
from app.repositories import issue_repository
from app.schemas.issue import (
    AttachmentSignedUrlOut,
    CitizenAttachmentListOut,
    CitizenAttachmentSummaryOut,
    CitizenIssueOut,
    CitizenMessageCreateRequest,
    IssueAttachmentOut,
    IssueCreateRequest,
    IssueLocationOut,
    IssueMessageListOut,
    IssueMessageOut,
    IssueTimelineOut,
    TimelineEntryOut,
)
from app.services import (
    duplicate_service,
    notification_service,
    priority_service,
    routing_service,
    storage_service,
)
from app.utils.file_validation import validate_and_inspect_image
from app.utils.geo import round_public_coordinate

REFERENCE_CITY_CODE = "CBE"
MAX_REF_CODE_RETRIES = 5


def format_reference_code(year: int, sequence_number: int) -> str:
    """Format canonical JanaSetu tracking code: `JS-CBE-YYYY-NNNNNN`."""
    return f"JS-{REFERENCE_CITY_CODE}-{year:04d}-{sequence_number:06d}"


def compute_initial_priority(base_severity: int, safety_hazard_flag: bool) -> tuple[str, float, dict]:
    """Backwards-compatible wrapper delegating initial priority calculation to `priority_service`."""
    return priority_service.compute_priority(
        base_severity=base_severity,
        safety_hazard_flag=safety_hazard_flag,
        linked_duplicate_count=0,
        age_days=0.0,
    )


def _to_citizen_issue_out(
    issue: CivicIssue,
    location: IssueLocation,
    category: IssueCategory,
    region: AdministrativeRegion,
    department: Optional[Department],
) -> CitizenIssueOut:
    return CitizenIssueOut(
        id=issue.id,
        reference_code=issue.reference_code,
        title=issue.title,
        description=issue.description,
        status=issue.status,
        priority_level=issue.priority_level,
        priority_score=float(issue.priority_score),
        priority_breakdown=issue.priority_breakdown or {},
        safety_hazard_flag=issue.safety_hazard_flag,
        category_id=category.id,
        category_code=category.code,
        category_name=category.name_en,
        region_id=region.id,
        region_name=region.name_en,
        department_id=department.id if department else None,
        department_name=department.name_en if department else None,
        asset_class_hint=issue.asset_class_hint,
        routing_explanation=issue.routing_explanation,
        is_demo_data=issue.is_demo_data,
        location=IssueLocationOut(
            latitude=float(location.latitude),
            longitude=float(location.longitude),
            public_lat=float(location.public_lat),
            public_lng=float(location.public_lng),
            address_text=location.address_text,
            landmark_text=location.landmark_text,
            ward_label=location.ward_label,
            location_source=location.location_source,
        ),
        submitted_at=issue.submitted_at,
        created_at=issue.created_at,
    )


def create_citizen_issue(
    db: Session,
    payload: IssueCreateRequest,
    current_user: AuthContext,
) -> CitizenIssueOut:
    """Validate and atomically create a civic issue for the authenticated reporter."""
    category = issue_repository.get_active_category(db, payload.category_id)
    if category is None:
        raise AppError(
            code="INVALID_CATEGORY",
            message="Selected issue category does not exist or is inactive.",
            status_code=400,
        )

    region = issue_repository.get_region_by_id(db, payload.region_id)
    if region is None:
        raise AppError(
            code="INVALID_REGION",
            message="Selected administrative region does not exist.",
            status_code=400,
        )

    routing_decision = routing_service.resolve_department(
        db, category.id, region, payload.asset_class_hint
    )
    rule = routing_decision.rule
    department = routing_decision.department
    routing_explanation = routing_decision.explanation
    priority_level, priority_score, priority_breakdown = compute_initial_priority(
        category.base_severity, payload.safety_hazard_flag
    )

    now = datetime.now(timezone.utc)
    prefix = f"JS-{REFERENCE_CITY_CODE}-{now.year:04d}-"
    normalized_hint = None if payload.asset_class_hint == "unknown" else payload.asset_class_hint

    # Advisory duplicate detection only — never merges, rejects, or boosts priority
    suggested_candidates = duplicate_service.find_potential_duplicates(
        db=db,
        category_id=category.id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        title=payload.title,
        description=payload.description,
        now=now,
    )
    suggested_dup_count = sum(1 for c in suggested_candidates if c.relation_type == "duplicate_of")
    suggested_rel_count = sum(1 for c in suggested_candidates if c.relation_type == "related_to")

    pub_lat = round_public_coordinate(payload.latitude, decimals=3)
    pub_lng = round_public_coordinate(payload.longitude, decimals=3)

    for attempt in range(MAX_REF_CODE_RETRIES):
        next_seq = issue_repository.get_max_reference_sequence_for_year(db, prefix) + 1 + attempt
        ref_code = format_reference_code(now.year, next_seq)

        issue = CivicIssue(
            reference_code=ref_code,
            reporter_id=current_user.user_id,  # Exclusively from verified JWT/auth context
            category_id=category.id,
            region_id=region.id,
            local_body_id=rule.local_body_id if rule else (department.local_body_id if department else None),
            current_department_id=department.id if department else None,
            routing_rule_id=rule.id if rule else None,
            asset_class_hint=normalized_hint,
            title=payload.title,
            description=payload.description,
            status="submitted",
            priority_level=priority_level,
            priority_score=priority_score,
            priority_breakdown=priority_breakdown,
            safety_hazard_flag=payload.safety_hazard_flag,
            is_public=True,
            is_demo_data=current_user.is_demo_account,
            routing_explanation=routing_explanation,
            submitted_at=now,
        )
        location = IssueLocation(
            issue_id=uuid.uuid4(),  # overwritten with issue.id in repository after flush
            latitude=round(payload.latitude, 6),
            longitude=round(payload.longitude, 6),
            public_lat=pub_lat,
            public_lng=pub_lng,
            address_text=payload.address_text,
            landmark_text=payload.landmark_text,
            ward_label=payload.ward_label or (region.name_en if region.region_type == "ward" else None),
            location_source=payload.location_source,
        )
        status_history = IssueStatusHistory(
            issue_id=uuid.uuid4(),
            from_status=None,
            to_status="submitted",
            changed_by=current_user.user_id,
            public_note=f"Issue submitted by citizen. {routing_explanation}",
        )
        assignment = (
            IssueAssignment(
                issue_id=uuid.uuid4(),
                from_department_id=None,
                to_department_id=department.id,
                assigned_by=None,  # System rule routing
                assignment_type="auto_route",
                reason=routing_explanation,
            )
            if department is not None
            else None
        )
        audit_log = AuditLog(
            actor_id=current_user.user_id,
            actor_role=current_user.role_codes[0] if current_user.role_codes else "citizen",
            action="issue.created",
            entity_type="civic_issues",
            region_id=region.id,
            department_id=department.id if department else None,
            summary_json={
                "reference_code": ref_code,
                "category_code": category.code,
                "priority_level": priority_level,
                "auto_routed_department": department.code if department else None,
                "safety_hazard_flag": payload.safety_hazard_flag,
                "suggested_duplicate_count": suggested_dup_count,
                "suggested_related_count": suggested_rel_count,
            },
        )
        suggested_relations = duplicate_service.build_suggested_relations(
            uuid.uuid4(),  # overwritten with issue.id in repository after flush
            suggested_candidates,
        )

        try:
            issue_repository.persist_issue_bundle(
                db,
                issue,
                location,
                status_history,
                assignment,
                audit_log,
                relations=suggested_relations or None,
            )
            notification_service.create_notification(
                db,
                recipient_user_id=current_user.user_id,
                notification_type="issue_created",
                title="Report submitted",
                body=f"Your civic report {issue.reference_code} has been submitted.",
                issue_id=issue.id,
                commit=False,
            )
            db.commit()
            db.refresh(issue)
            db.refresh(location)
            return _to_citizen_issue_out(issue, location, category, region, department)
        except IntegrityError as exc:
            db.rollback()
            err_text = str(exc.orig).lower() if exc.orig else str(exc).lower()
            if "reference_code" in err_text and attempt < MAX_REF_CODE_RETRIES - 1:
                continue
            raise AppError(
                code="ISSUE_CREATION_FAILED",
                message="Could not save the civic issue due to a database constraint conflict.",
                status_code=409,
            ) from exc
        except Exception as exc:
            db.rollback()
            raise AppError(
                code="ISSUE_CREATION_FAILED",
                message="Could not create the civic issue. No partial data was saved.",
                status_code=500,
            ) from exc

    raise AppError(
        code="REFERENCE_CODE_CONFLICT",
        message="Could not allocate a unique tracking reference code. Please try again.",
        status_code=409,
    )


def get_my_issues(
    db: Session,
    current_user: AuthContext,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[CitizenIssueOut], int]:
    rows, total = issue_repository.list_issues_for_reporter(
        db, current_user.user_id, limit=limit, offset=offset
    )
    items = [
        _to_citizen_issue_out(issue, loc, cat, reg, dept)
        for issue, loc, cat, reg, dept in rows
    ]
    return items, total


def get_my_issue_by_id(
    db: Session,
    issue_id: uuid.UUID,
    current_user: AuthContext,
) -> CitizenIssueOut:
    row = issue_repository.get_issue_detail_for_reporter(db, issue_id, current_user.user_id)
    if row is None:
        raise AppError(
            code="NOT_FOUND",
            message="Civic issue not found.",
            status_code=404,
        )
    return _to_citizen_issue_out(*row)


def attach_issue_evidence(
    db: Session,
    issue_id: uuid.UUID,
    content: bytes,
    filename: Optional[str],
    declared_mime: Optional[str],
    current_user: AuthContext,
) -> IssueAttachmentOut:
    """Validate and store a private evidence image for an issue owned by `current_user`.

    Consistency sequence:
    1. Verify issue exists and belongs to the authenticated citizen.
    2. Validate actual image bytes, format, dimensions, SHA-256, and EXIF.
    3. Upload to private Supabase Storage with an unpredictable UUID path.
    4. Persist `issue_attachments` + `audit_logs` atomically.
    5. On DB failure, perform best-effort deletion of the uploaded Storage object
       without masking the original error.
    """
    issue = issue_repository.get_issue_for_owner(db, issue_id, current_user.user_id)
    if issue is None:
        raise AppError(
            code="NOT_FOUND",
            message="Civic issue not found.",
            status_code=404,
        )

    settings = get_settings()
    validated = validate_and_inspect_image(
        content=content,
        filename=filename,
        declared_mime=declared_mime,
        max_upload_mb=settings.max_upload_mb,
    )

    bucket = settings.storage_bucket_private
    object_path = f"issues/{issue.id}/{uuid.uuid4().hex}.{validated.canonical_ext}"

    storage_service.upload_private_object(
        bucket=bucket,
        object_path=object_path,
        content=validated.content,
        content_type=validated.canonical_mime,
    )

    attachment = IssueAttachment(
        issue_id=issue.id,
        uploaded_by=current_user.user_id,  # Exclusively from verified JWT/auth context
        storage_bucket=bucket,
        storage_path=object_path,
        mime_type=validated.canonical_mime,
        file_size_bytes=validated.file_size_bytes,
        sha256_hash=validated.sha256_hash,
        width_px=validated.width_px,
        height_px=validated.height_px,
        exif_metadata=validated.exif_metadata,
        quality_signals=validated.quality_signals,
        is_public_permitted=False,  # Private evidence by default
    )
    audit_log = AuditLog(
        actor_id=current_user.user_id,
        actor_role=current_user.role_codes[0] if current_user.role_codes else "citizen",
        action="issue.attachment_uploaded",
        entity_type="issue_attachments",
        region_id=issue.region_id,
        department_id=issue.current_department_id,
        summary_json={
            "issue_id": str(issue.id),
            "mime_type": validated.canonical_mime,
            "file_size_bytes": validated.file_size_bytes,
            "sha256_prefix": validated.sha256_hash[:12],
        },
    )

    try:
        issue_repository.persist_attachment(db, attachment, audit_log)
        db.commit()
        db.refresh(attachment)
    except Exception as exc:
        db.rollback()
        # Best-effort cleanup so failed DB writes do not orphan private Storage objects
        try:
            storage_service.delete_private_object(bucket, object_path)
        except Exception:
            pass
        raise AppError(
            code="ATTACHMENT_PERSIST_FAILED",
            message="Could not save attachment metadata. Upload cleanup was attempted.",
            status_code=500,
        ) from exc

    return IssueAttachmentOut(
        id=attachment.id,
        issue_id=attachment.issue_id,
        storage_bucket=attachment.storage_bucket,
        storage_path=attachment.storage_path,
        mime_type=attachment.mime_type,
        file_size_bytes=attachment.file_size_bytes,
        sha256_hash=attachment.sha256_hash,
        width_px=attachment.width_px,
        height_px=attachment.height_px,
        exif_metadata=attachment.exif_metadata,
        quality_signals=attachment.quality_signals,
        is_public_permitted=attachment.is_public_permitted,
        created_at=attachment.created_at,
    )


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _require_owned_issue(
    db: Session,
    issue_id: uuid.UUID,
    current_user: AuthContext,
) -> CivicIssue:
    issue = issue_repository.get_issue_for_owner(db, issue_id, current_user.user_id)
    if issue is None:
        raise AppError(
            code="NOT_FOUND",
            message="Civic issue not found.",
            status_code=404,
        )
    return issue


def get_my_issue_timeline(
    db: Session,
    issue_id: uuid.UUID,
    current_user: AuthContext,
) -> IssueTimelineOut:
    """Return citizen-safe chronological status timeline (`internal_note` strictly omitted)."""
    issue = _require_owned_issue(db, issue_id, current_user)
    rows = issue_repository.list_status_history_for_issue(db, issue.id)
    items = [
        TimelineEntryOut(
            id=row.id,
            from_status=row.from_status,
            to_status=row.to_status,
            public_note=row.public_note,
            created_at=_ensure_utc(row.created_at),
        )
        for row in rows
    ]
    return IssueTimelineOut(issue_id=issue.id, items=items)


def list_my_issue_attachments(
    db: Session,
    issue_id: uuid.UUID,
    current_user: AuthContext,
) -> CitizenAttachmentListOut:
    """Return citizen-safe attachment metadata without exposing raw storage paths."""
    issue = _require_owned_issue(db, issue_id, current_user)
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


def get_my_attachment_signed_url(
    db: Session,
    issue_id: uuid.UUID,
    attachment_id: uuid.UUID,
    current_user: AuthContext,
) -> AttachmentSignedUrlOut:
    """Generate a short-lived signed download URL after verifying ownership & bucket."""
    issue = _require_owned_issue(db, issue_id, current_user)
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


def list_my_issue_messages(
    db: Session,
    issue_id: uuid.UUID,
    current_user: AuthContext,
) -> IssueMessageListOut:
    """Return only public (`is_internal = False`) messages sorted oldest first."""
    issue = _require_owned_issue(db, issue_id, current_user)
    rows = issue_repository.list_public_messages_for_issue(db, issue.id)
    items = [
        IssueMessageOut(
            id=row.id,
            issue_id=row.issue_id,
            sender_role_label=row.sender_role_label,
            message_text=row.message_text,
            is_own_message=(row.sender_id == current_user.user_id),
            created_at=_ensure_utc(row.created_at),
        )
        for row in rows
    ]
    return IssueMessageListOut(issue_id=issue.id, items=items)


def send_citizen_issue_message(
    db: Session,
    issue_id: uuid.UUID,
    payload: CitizenMessageCreateRequest,
    current_user: AuthContext,
) -> IssueMessageOut:
    """Persist a public message from the authenticated issue owner with audit log."""
    issue = _require_owned_issue(db, issue_id, current_user)

    msg = IssueCommunication(
        issue_id=issue.id,
        sender_id=current_user.user_id,  # Exclusively from verified JWT/auth context
        sender_role_label="Citizen",
        message_text=payload.message_text,
        is_internal=False,  # Citizens can NEVER create internal notes
    )
    audit_log = AuditLog(
        actor_id=current_user.user_id,
        actor_role=current_user.role_codes[0] if current_user.role_codes else "citizen",
        action="issue.citizen_message_sent",
        entity_type="issue_communications",
        region_id=issue.region_id,
        department_id=issue.current_department_id,
        summary_json={
            "issue_id": str(issue.id),
            "message_length": len(payload.message_text),
            "is_internal": False,
        },
    )

    try:
        issue_repository.persist_communication(db, msg, audit_log)
        if issue.assigned_operator_id is not None and issue.assigned_operator_id != current_user.user_id:
            notification_service.create_notification(
                db,
                recipient_user_id=issue.assigned_operator_id,
                notification_type="public_message",
                title="New citizen message",
                body=f"A new message was posted on report {issue.reference_code}.",
                issue_id=issue.id,
                commit=False,
            )
        db.commit()
        db.refresh(msg)
    except Exception as exc:
        db.rollback()
        raise AppError(
            code="MESSAGE_SEND_FAILED",
            message="Could not send your message. Please try again.",
            status_code=500,
        ) from exc

    return IssueMessageOut(
        id=msg.id,
        issue_id=msg.issue_id,
        sender_role_label=msg.sender_role_label,
        message_text=msg.message_text,
        is_own_message=True,
        created_at=_ensure_utc(msg.created_at),
    )
