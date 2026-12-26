"""Independent human verification workflow service (Day 9 Task 4).

Security Guarantees:
- Only authenticated operational supervisors/admins holding `verification:approve`
  may submit decisions (`dept_operator`, `platform_admin`-only, `citizen`, and
  `public_visitor` are strictly blocked).
- Enforces strict independence: `current_user.user_id != evidence.submitted_by`
  (`403 FORBIDDEN_SELF_VERIFICATION`).
- Never manipulates `civic_issues.status` directly — delegates strictly to
  `issue_state_service.transition_issue_status(..., commit=False)`.
- Persists `VerificationRecord`, status update, `IssueStatusHistory`, and `AuditLog`
  atomically inside ONE database transaction (rolls back completely on any failure).
- CV advisory signals are informational only and never auto-approve or auto-reject.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import AuthContext
from app.models.entities import (
    AuditLog,
    ResolutionEvidence,
    UserProfile,
    VerificationRecord,
)
from app.schemas.verification import (
    VerificationDecisionResponse,
    VerificationHistoryOut,
    VerificationRecordOut,
    VerificationSubmitRequest,
)
from app.services import issue_state_service, notification_service, scope_service

DECISION_TARGET_STATUS: dict[str, str] = {
    "approved": "resolved",
    "needs_rework": "in_progress",
    "rejected": "in_progress",
}

DECISION_LABELS: dict[str, str] = {
    "approved": "Verification approved",
    "needs_rework": "Verification marked needs rework",
    "rejected": "Verification rejected",
}


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _require_verifier_role(user: AuthContext) -> None:
    if scope_service.is_platform_admin_only(user):
        raise AppError(
            code="FORBIDDEN",
            message="Platform Admin technical role is not authorized to verify resolution evidence.",
            status_code=403,
        )
    if not (set(user.role_codes) & issue_state_service.SUPERVISOR_AND_ADMIN_ROLES):
        raise AppError(
            code="FORBIDDEN",
            message="Your role is not authorized to perform independent verification.",
            status_code=403,
        )
    if "verification:approve" not in user.permissions:
        raise AppError(
            code="FORBIDDEN",
            message="Missing required permission: verification:approve.",
            status_code=403,
        )


def _to_record_out(
    rec: VerificationRecord,
    verifier_name: Optional[str],
) -> VerificationRecordOut:
    return VerificationRecordOut(
        id=rec.id,
        issue_id=rec.issue_id,
        evidence_id=rec.evidence_id,
        verifier_id=rec.verifier_id,
        verifier_name=verifier_name,
        decision=rec.decision,
        checklist_json=rec.checklist_json or {},
        remarks=rec.remarks,
        verified_at=_ensure_utc(rec.verified_at),
    )


def submit_verification_decision(
    db: Session,
    issue_id: uuid.UUID,
    payload: VerificationSubmitRequest,
    current_user: AuthContext,
) -> VerificationDecisionResponse:
    """Validate independence, persist `VerificationRecord`, transition state & audit atomically."""
    _require_verifier_role(current_user)

    scope = scope_service.resolve_gov_issue_scope(db, current_user)
    issue = scope_service.get_scoped_issue_or_404(db, issue_id, scope)

    evidence = db.execute(
        select(ResolutionEvidence).where(
            ResolutionEvidence.id == payload.evidence_id,
            ResolutionEvidence.issue_id == issue.id,
        )
    ).scalar_one_or_none()
    if evidence is None:
        raise AppError(
            code="NOT_FOUND",
            message="Resolution evidence record not found for this issue.",
            status_code=404,
        )

    # Strict independent verification guard
    if current_user.user_id == evidence.submitted_by:
        raise AppError(
            code="FORBIDDEN_SELF_VERIFICATION",
            message="You cannot independently verify resolution evidence that you personally submitted.",
            status_code=403,
        )

    if issue.status != "pending_verification":
        raise AppError(
            code="INVALID_ISSUE_STATUS",
            message=(
                f"Issue must be in 'pending_verification' status to record verification "
                f"(current status: '{issue.status}')."
            ),
            status_code=409,
        )

    target_status = DECISION_TARGET_STATUS[payload.decision]
    previous_status = issue.status
    now = datetime.now(timezone.utc)
    verifier_role = current_user.role_codes[0] if current_user.role_codes else None

    record = VerificationRecord(
        issue_id=issue.id,
        evidence_id=evidence.id,
        verifier_id=current_user.user_id,  # Exclusively from verified auth context
        decision=payload.decision,
        checklist_json=payload.checklist_json.model_dump(),
        remarks=payload.remarks,
        verified_at=now,
    )

    try:
        db.add(record)
        db.flush()  # Makes approved VerificationRecord visible to state-machine check in same TX

        public_note = f"{DECISION_LABELS[payload.decision]}: {payload.remarks}"
        updated_issue, _ = issue_state_service.transition_issue_status(
            db,
            issue=issue,
            to_status=target_status,
            current_user=current_user,
            public_note=public_note,
            commit=False,
        )

        audit_log = AuditLog(
            actor_id=current_user.user_id,
            actor_role=verifier_role,
            action="issue.verification_recorded",
            entity_type="verification_records",
            entity_id=record.id,
            region_id=issue.region_id,
            department_id=issue.current_department_id,
            summary_json={
                "verification_id": str(record.id),
                "issue_id": str(issue.id),
                "evidence_id": str(evidence.id),
                "verifier_id": str(current_user.user_id),
                "verifier_role": verifier_role,
                "decision": payload.decision,
                "from_status": previous_status,
                "to_status": target_status,
                "verified_at": now.isoformat(),
            },
        )
        db.add(audit_log)
        recipients = dict.fromkeys([issue.reporter_id, evidence.submitted_by])
        for recipient_id in recipients:
            if recipient_id == current_user.user_id:
                continue
            notification_service.create_notification(
                db,
                recipient_user_id=recipient_id,
                notification_type="verification_decision",
                title="Verification decision recorded",
                body=(
                    f"Verification decision '{payload.decision}' recorded "
                    f"for report {issue.reference_code}."
                ),
                issue_id=issue.id,
                commit=False,
            )
        db.commit()
        db.refresh(record)
        db.refresh(updated_issue)
    except AppError:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise AppError(
            code="VERIFICATION_FAILED",
            message="Could not save verification decision. No partial changes were made.",
            status_code=500,
        ) from exc

    profile = db.get(UserProfile, current_user.user_id)
    verifier_name = profile.full_name if profile else current_user.full_name
    return VerificationDecisionResponse(
        verification=_to_record_out(record, verifier_name),
        issue_id=updated_issue.id,
        reference_code=updated_issue.reference_code,
        previous_status=previous_status,
        new_status=updated_issue.status,
    )


def list_verification_history(
    db: Session,
    issue_id: uuid.UUID,
    current_user: AuthContext,
) -> VerificationHistoryOut:
    """Return scoped historical verification records (blocked for `platform_admin`-only)."""
    if scope_service.is_platform_admin_only(current_user):
        raise AppError(
            code="FORBIDDEN",
            message="Platform Admin technical role is not authorized to view verification records.",
            status_code=403,
        )

    scope = scope_service.resolve_gov_issue_scope(db, current_user)
    issue = scope_service.get_scoped_issue_or_404(db, issue_id, scope)

    rows = db.execute(
        select(VerificationRecord, UserProfile.full_name)
        .outerjoin(UserProfile, UserProfile.user_id == VerificationRecord.verifier_id)
        .where(VerificationRecord.issue_id == issue.id)
        .order_by(VerificationRecord.verified_at.asc(), VerificationRecord.id.asc())
    ).all()

    items = [_to_record_out(rec, full_name) for rec, full_name in rows]
    return VerificationHistoryOut(issue_id=issue.id, items=items)
