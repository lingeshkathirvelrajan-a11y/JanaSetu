"""Resolution evidence upload, exact SHA-256 reuse detection & signed-URL service (Day 9 Task 2).

Security Guarantees:
- Only authorized operational roles holding `evidence:submit` may upload evidence;
  `dept_operator`-only callers may upload ONLY for issues assigned directly to them.
- `public_visitor`, `citizen`, and `platform_admin`-only are strictly blocked (`403`).
- Validates actual image bytes via `file_validation.py` before touching Storage.
- Stores files privately under `resolution/{issue_id}/{uuid}.{ext}` in `janasetu-evidence-private`.
- Performs best-effort Storage cleanup if DB persistence fails after upload.
- Exact SHA-256 reuse detection exposes boolean flags only — never another issue's metadata.
- Never logs image bytes, signed URLs, credentials, raw EXIF GPS, or storage paths.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import AuthContext
from app.models.entities import (
    AuditLog,
    IssueAttachment,
    ResolutionEvidence,
    UserProfile,
)
from app.schemas.verification import (
    EvidenceSignedUrlOut,
    ResolutionEvidenceListOut,
    ResolutionEvidenceOut,
)
from app.services import (
    cv_advisory_service,
    notification_service,
    scope_service,
    storage_service,
)
from app.utils.file_validation import validate_and_inspect_image

ELIGIBLE_EVIDENCE_STATUSES = frozenset({"assigned", "in_progress"})
SUPERVISOR_OR_ADMIN_ROLES = frozenset({
    "dept_supervisor",
    "district_admin",
    "state_admin",
    "central_admin",
})
MIN_WORK_SUMMARY_LEN = 5
MAX_WORK_SUMMARY_LEN = 2000


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _is_operator_only(user: AuthContext) -> bool:
    roles = set(user.role_codes)
    return "dept_operator" in roles and not bool(roles & SUPERVISOR_OR_ADMIN_ROLES)


def _parse_declared_timestamp(raw_value: Optional[str]) -> Optional[datetime]:
    if raw_value is None or not raw_value.strip():
        return None
    cleaned = raw_value.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(cleaned)
    except ValueError as exc:
        raise AppError(
            code="INVALID_DATETIME",
            message="captured_at_declared must be a valid ISO-8601 date/time string.",
            status_code=400,
        ) from exc
    return _ensure_utc(parsed)


def detect_hash_reuse(db: Session, sha256_hash: str) -> dict:
    """Check exact SHA-256 digest reuse using indexed existence queries only.

    Returns advisory boolean flags without exposing any other issue's metadata,
    user identity, storage path, or citizen information.
    """
    before_match = (
        db.execute(
            select(IssueAttachment.id)
            .where(IssueAttachment.sha256_hash == sha256_hash)
            .limit(1)
        ).first()
        is not None
    )
    prev_res_match = (
        db.execute(
            select(ResolutionEvidence.id)
            .where(ResolutionEvidence.sha256_hash == sha256_hash)
            .limit(1)
        ).first()
        is not None
    )
    any_match = before_match or prev_res_match

    if any_match:
        advisory_note = (
            "Advisory warning: An identical image SHA-256 hash already exists in the platform. "
            "Human review is required — a matching hash does not by itself prove misconduct."
        )
    else:
        advisory_note = (
            "No exact SHA-256 match found in existing attachments or prior resolution evidence. "
            "Human verification is still required; automated checks do not prove repair."
        )

    return {
        "analysis_stage": "day9_hash_reuse_check",
        "before_evidence_hash_match": before_match,
        "previous_resolution_evidence_hash_match": prev_res_match,
        "any_hash_reuse_detected": any_match,
        "opencv_analyzed": False,
        "advisory_note": advisory_note,
    }


def _to_evidence_out(
    ev: ResolutionEvidence,
    submitter_name: Optional[str],
) -> ResolutionEvidenceOut:
    return ResolutionEvidenceOut(
        id=ev.id,
        issue_id=ev.issue_id,
        submitted_by=ev.submitted_by,
        submitted_by_name=submitter_name,
        mime_type=ev.mime_type,
        file_size_bytes=ev.file_size_bytes,
        sha256_hash=ev.sha256_hash,
        width_px=ev.width_px,
        height_px=ev.height_px,
        captured_at_declared=_ensure_utc(ev.captured_at_declared),
        exif_available=bool(isinstance(ev.exif_metadata, dict) and ev.exif_metadata.get("exif_present")),
        exif_metadata=ev.exif_metadata,
        cv_signals=ev.cv_signals,
        work_summary=ev.work_summary,
        is_public_permitted=ev.is_public_permitted,
        created_at=_ensure_utc(ev.created_at),
    )


def submit_resolution_evidence(
    db: Session,
    *,
    issue_id: uuid.UUID,
    content: bytes,
    filename: Optional[str],
    declared_mime: Optional[str],
    work_summary: str,
    captured_at_declared: Optional[str],
    current_user: AuthContext,
) -> ResolutionEvidenceOut:
    """Validate, check SHA-256 reuse, upload privately, and persist resolution evidence."""
    if not scope_service.can_view_private_evidence(current_user):
        raise AppError(
            code="FORBIDDEN_EVIDENCE_SUBMIT",
            message="Your role is not authorized to submit resolution evidence.",
            status_code=403,
        )
    if "evidence:submit" not in current_user.permissions:
        raise AppError(
            code="FORBIDDEN",
            message="Missing required permission: evidence:submit.",
            status_code=403,
        )

    scope = scope_service.resolve_gov_issue_scope(db, current_user)
    issue = scope_service.get_scoped_issue_or_404(db, issue_id, scope)

    # Assigned-operator rule: operators may only submit evidence for issues assigned to them
    if _is_operator_only(current_user) and issue.assigned_operator_id != current_user.user_id:
        raise AppError(
            code="FORBIDDEN",
            message="Department operators may only submit resolution evidence for issues assigned to them.",
            status_code=403,
        )

    if issue.status not in ELIGIBLE_EVIDENCE_STATUSES:
        raise AppError(
            code="INVALID_ISSUE_STATUS",
            message=(
                f"Resolution evidence cannot be submitted while issue status is '{issue.status}'. "
                "Eligible statuses: assigned, in_progress."
            ),
            status_code=409,
        )

    clean_summary = (work_summary or "").strip()
    if len(clean_summary) < MIN_WORK_SUMMARY_LEN or len(clean_summary) > MAX_WORK_SUMMARY_LEN:
        raise AppError(
            code="INVALID_WORK_SUMMARY",
            message=f"work_summary must be between {MIN_WORK_SUMMARY_LEN} and {MAX_WORK_SUMMARY_LEN} characters.",
            status_code=400,
        )
    declared_dt = _parse_declared_timestamp(captured_at_declared)

    settings = get_settings()
    validated = validate_and_inspect_image(
        content=content,
        filename=filename,
        declared_mime=declared_mime,
        max_upload_mb=settings.max_upload_mb,
    )

    reuse_signals = detect_hash_reuse(db, validated.sha256_hash)

    # Optional same-issue before-photo fetch for advisory CV comparison (never cross-issue!)
    before_image_bytes: Optional[bytes] = None
    same_issue_before = db.execute(
        select(IssueAttachment)
        .where(
            IssueAttachment.issue_id == issue.id,
            IssueAttachment.storage_bucket == settings.storage_bucket_private,
        )
        .order_by(IssueAttachment.created_at.asc(), IssueAttachment.id.asc())
        .limit(1)
    ).scalar_one_or_none()
    if same_issue_before is not None:
        before_image_bytes = storage_service.download_private_object(
            bucket=same_issue_before.storage_bucket,
            object_path=same_issue_before.storage_path,
            max_bytes=settings.max_upload_mb * 1024 * 1024,
        )

    # Non-fatal advisory OpenCV analysis — preserves all existing hash-reuse fields
    cv_result = cv_advisory_service.analyze_resolution_evidence(
        after_image_bytes=validated.content,
        before_image_bytes=before_image_bytes,
    )
    combined_signals = {
        **reuse_signals,
        **cv_result,
        "opencv_analyzed": cv_result.get("cv_analysis_status") == "completed",
    }

    bucket = settings.storage_bucket_private
    object_path = f"resolution/{issue.id}/{uuid.uuid4().hex}.{validated.canonical_ext}"

    storage_service.upload_private_object(
        bucket=bucket,
        object_path=object_path,
        content=validated.content,
        content_type=validated.canonical_mime,
    )

    evidence = ResolutionEvidence(
        issue_id=issue.id,
        submitted_by=current_user.user_id,  # Exclusively from verified JWT/auth context
        storage_bucket=bucket,
        storage_path=object_path,
        mime_type=validated.canonical_mime,
        file_size_bytes=validated.file_size_bytes,
        sha256_hash=validated.sha256_hash,
        width_px=validated.width_px,
        height_px=validated.height_px,
        captured_at_declared=declared_dt,
        exif_metadata=validated.exif_metadata,
        cv_signals=combined_signals,
        work_summary=clean_summary,
        is_public_permitted=False,  # Private by default until approved/policy enables
    )

    try:
        db.add(evidence)
        db.flush()

        audit_log = AuditLog(
            actor_id=current_user.user_id,
            actor_role=current_user.role_codes[0] if current_user.role_codes else None,
            action="issue.resolution_evidence_submitted",
            entity_type="resolution_evidence",
            entity_id=evidence.id,
            region_id=issue.region_id,
            department_id=issue.current_department_id,
            summary_json={
                "issue_id": str(issue.id),
                "evidence_id": str(evidence.id),
                "mime_type": validated.canonical_mime,
                "file_size_bytes": validated.file_size_bytes,
                "sha256_hash": validated.sha256_hash,
                "before_evidence_hash_match": reuse_signals["before_evidence_hash_match"],
                "previous_resolution_evidence_hash_match": reuse_signals[
                    "previous_resolution_evidence_hash_match"
                ],
                "any_hash_reuse_detected": reuse_signals["any_hash_reuse_detected"],
            },
        )
        db.add(audit_log)
        reviewer_ids = notification_service.resolve_scoped_reviewer_ids(
            db,
            department_id=issue.current_department_id,
            region_id=issue.region_id,
            exclude_user_id=current_user.user_id,
        )
        for reviewer_id in reviewer_ids:
            notification_service.create_notification(
                db,
                recipient_user_id=reviewer_id,
                notification_type="evidence_submitted",
                title="Resolution evidence awaiting review",
                body=f"Resolution evidence awaiting review for report {issue.reference_code}.",
                issue_id=issue.id,
                commit=False,
            )
        db.commit()
        db.refresh(evidence)
    except Exception as exc:
        db.rollback()
        # Best-effort cleanup so failed DB writes never orphan private Storage objects
        try:
            storage_service.delete_private_object(bucket, object_path)
        except Exception:
            pass
        raise AppError(
            code="EVIDENCE_PERSIST_FAILED",
            message="Could not save resolution evidence metadata. Upload cleanup was attempted.",
            status_code=500,
        ) from exc

    profile = db.get(UserProfile, current_user.user_id)
    return _to_evidence_out(evidence, profile.full_name if profile else current_user.full_name)


def list_resolution_evidence(
    db: Session,
    issue_id: uuid.UUID,
    current_user: AuthContext,
) -> ResolutionEvidenceListOut:
    """List resolution evidence metadata strictly within caller's scope (no storage paths)."""
    if not scope_service.can_view_private_evidence(current_user):
        raise AppError(
            code="FORBIDDEN_EVIDENCE_ACCESS",
            message="Your role is not authorized to access individual private resolution evidence.",
            status_code=403,
        )

    scope = scope_service.resolve_gov_issue_scope(db, current_user)
    issue = scope_service.get_scoped_issue_or_404(db, issue_id, scope)

    rows = db.execute(
        select(ResolutionEvidence, UserProfile.full_name)
        .outerjoin(UserProfile, UserProfile.user_id == ResolutionEvidence.submitted_by)
        .where(ResolutionEvidence.issue_id == issue.id)
        .order_by(ResolutionEvidence.created_at.asc(), ResolutionEvidence.id.asc())
    ).all()

    items = [_to_evidence_out(ev, full_name) for ev, full_name in rows]
    return ResolutionEvidenceListOut(issue_id=issue.id, items=items)


def get_resolution_evidence_signed_url(
    db: Session,
    issue_id: uuid.UUID,
    evidence_id: uuid.UUID,
    current_user: AuthContext,
) -> EvidenceSignedUrlOut:
    """Generate a short-lived signed download URL (max 300s) for scoped resolution evidence."""
    if not scope_service.can_view_private_evidence(current_user):
        raise AppError(
            code="FORBIDDEN_EVIDENCE_ACCESS",
            message="Your role is not authorized to access individual private resolution evidence.",
            status_code=403,
        )

    scope = scope_service.resolve_gov_issue_scope(db, current_user)
    issue = scope_service.get_scoped_issue_or_404(db, issue_id, scope)

    evidence = db.execute(
        select(ResolutionEvidence).where(
            ResolutionEvidence.id == evidence_id,
            ResolutionEvidence.issue_id == issue.id,
        )
    ).scalar_one_or_none()
    settings = get_settings()

    if evidence is None or evidence.storage_bucket != settings.storage_bucket_private:
        raise AppError(
            code="NOT_FOUND",
            message="Resolution evidence record not found.",
            status_code=404,
        )

    signed_url, expires_in = storage_service.create_signed_download_url(
        bucket=evidence.storage_bucket,
        object_path=evidence.storage_path,
        expires_in_seconds=storage_service.DEFAULT_SIGNED_URL_EXPIRES_SECONDS,
    )
    return EvidenceSignedUrlOut(
        evidence_id=evidence.id,
        issue_id=issue.id,
        signed_url=signed_url,
        expires_in_seconds=expires_in,
        mime_type=evidence.mime_type,
    )
