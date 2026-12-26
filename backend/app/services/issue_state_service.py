"""Canonical civic issue lifecycle state machine service (Day 8 Task 2).

Follows `MODULE_SPECIFICATIONS.md` strictly — zero invented statuses or transitions.
- Invalid transitions return HTTP `409 Conflict`.
- Checks caller role and required permissions before allowing transitions.
- Prevents unauthorized self-verification on `pending_verification -> resolved`.
- Gates Day 9 evidence/verification prerequisites honestly (`409` if missing).
- Persists issue status update, `issue_status_history`, and `audit_logs` atomically.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import AuthContext
from app.models.entities import (
    AuditLog,
    CivicIssue,
    IssueStatusHistory,
    ResolutionEvidence,
    VerificationRecord,
)
from app.services import notification_service

SUPERVISOR_AND_ADMIN_ROLES = frozenset({
    "dept_supervisor",
    "district_admin",
    "state_admin",
    "central_admin",
})
OPERATOR_AND_ABOVE_ROLES = SUPERVISOR_AND_ADMIN_ROLES | {"dept_operator"}

# Exact transition map from MODULE_SPECIFICATIONS.md
ALLOWED_TRANSITIONS: dict[str, dict[str, frozenset[str]]] = {
    "submitted": {
        "under_review": SUPERVISOR_AND_ADMIN_ROLES,
        "assigned": SUPERVISOR_AND_ADMIN_ROLES,
        "duplicate": SUPERVISOR_AND_ADMIN_ROLES,
        "rejected": SUPERVISOR_AND_ADMIN_ROLES,
    },
    "under_review": {
        "assigned": SUPERVISOR_AND_ADMIN_ROLES,
        "duplicate": SUPERVISOR_AND_ADMIN_ROLES,
        "rejected": SUPERVISOR_AND_ADMIN_ROLES,
    },
    "assigned": {
        "in_progress": OPERATOR_AND_ABOVE_ROLES,
        "assigned": OPERATOR_AND_ABOVE_ROLES,
        "under_review": OPERATOR_AND_ABOVE_ROLES,
    },
    "in_progress": {
        "pending_verification": OPERATOR_AND_ABOVE_ROLES,
        "assigned": OPERATOR_AND_ABOVE_ROLES,
    },
    "pending_verification": {
        "resolved": SUPERVISOR_AND_ADMIN_ROLES,
        "in_progress": SUPERVISOR_AND_ADMIN_ROLES,
        "disputed": SUPERVISOR_AND_ADMIN_ROLES,
    },
    "resolved": {
        "closed": SUPERVISOR_AND_ADMIN_ROLES,
        "disputed": SUPERVISOR_AND_ADMIN_ROLES,
    },
    "disputed": {
        "reopened": SUPERVISOR_AND_ADMIN_ROLES,
        "closed": SUPERVISOR_AND_ADMIN_ROLES,
    },
    "reopened": {
        "assigned": SUPERVISOR_AND_ADMIN_ROLES,
        "in_progress": SUPERVISOR_AND_ADMIN_ROLES,
    },
    "closed": {},
    "duplicate": {},
    "rejected": {},
}

CANONICAL_STATUSES = frozenset(ALLOWED_TRANSITIONS.keys())

# Reporter-initiated transitions documented in MODULE_SPECIFICATIONS.md.
# Strictly forbids bypassing Day 9 verification (`pending_verification -> closed`).
REPORTER_ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "pending_verification": frozenset({"disputed"}),
    "resolved": frozenset({"closed", "disputed"}),
}


def _is_assigned_operator_only(user: AuthContext) -> bool:
    roles = set(user.role_codes)
    return "dept_operator" in roles and not bool(roles & SUPERVISOR_AND_ADMIN_ROLES)


def _has_mandatory_note(public_note: Optional[str], internal_note: Optional[str]) -> bool:
    return bool((public_note and public_note.strip()) or (internal_note and internal_note.strip()))


def transition_issue_status(
    db: Session,
    *,
    issue: CivicIssue,
    to_status: str,
    current_user: AuthContext,
    public_note: Optional[str] = None,
    internal_note: Optional[str] = None,
    commit: bool = True,
) -> tuple[CivicIssue, IssueStatusHistory]:
    """Validate and atomically transition `issue.status` to `to_status`."""
    from_status = issue.status

    if to_status not in CANONICAL_STATUSES:
        raise AppError(
            code="INVALID_STATUS",
            message=f"'{to_status}' is not a valid civic issue status.",
            status_code=400,
        )

    allowed_targets = ALLOWED_TRANSITIONS.get(from_status, {})
    if to_status not in allowed_targets:
        raise AppError(
            code="INVALID_STATUS_TRANSITION",
            message=f"Transition from '{from_status}' to '{to_status}' is not allowed.",
            status_code=409,
        )

    required_roles = allowed_targets[to_status]
    caller_roles = set(current_user.role_codes)
    if not (caller_roles & required_roles):
        raise AppError(
            code="FORBIDDEN_STATUS_TRANSITION",
            message=f"Your role is not authorized to transition an issue from '{from_status}' to '{to_status}'.",
            status_code=403,
        )

    # Extra permission checks matching ROLE_PERMISSION_MAP
    if "issue:update_status" not in current_user.permissions:
        raise AppError(
            code="FORBIDDEN",
            message="Missing required permission: issue:update_status.",
            status_code=403,
        )

    clean_public = public_note.strip() if public_note else None
    clean_internal = internal_note.strip() if internal_note else None

    if clean_internal and "notes:view_internal" not in current_user.permissions:
        raise AppError(
            code="FORBIDDEN",
            message="Missing required permission to attach internal notes.",
            status_code=403,
        )

    # Operators may only transition assigned/in_progress issues assigned specifically to them
    if _is_assigned_operator_only(current_user) and from_status in ("assigned", "in_progress"):
        if issue.assigned_operator_id != current_user.user_id:
            raise AppError(
                code="FORBIDDEN",
                message="Department operators may only update status on issues assigned to them.",
                status_code=403,
            )

    # Mandatory note checks from MODULE_SPECIFICATIONS.md
    if to_status in ("duplicate", "rejected") and not _has_mandatory_note(clean_public, clean_internal):
        raise AppError(
            code="REASON_REQUIRED",
            message=f"A note explaining why the issue is marked '{to_status}' is required.",
            status_code=400,
        )
    if from_status == "disputed" and to_status in ("reopened", "closed") and not _has_mandatory_note(clean_public, clean_internal):
        raise AppError(
            code="REASON_REQUIRED",
            message="A review note explaining the dispute decision is required.",
            status_code=400,
        )

    # Permission gate for reopening disputed issues
    if to_status == "reopened" and "issue:reopen" not in current_user.permissions:
        raise AppError(
            code="FORBIDDEN",
            message="Missing required permission: issue:reopen.",
            status_code=403,
        )

    # Day 9 evidence prerequisite: in_progress -> pending_verification
    if to_status == "pending_verification":
        ev_count = db.execute(
            select(func.count(ResolutionEvidence.id)).where(
                ResolutionEvidence.issue_id == issue.id
            )
        ).scalar_one()
        if ev_count < 1:
            raise AppError(
                code="RESOLUTION_EVIDENCE_REQUIRED",
                message="At least one resolution evidence record is required before moving to pending_verification.",
                status_code=409,
            )

    # Day 9 human verification + anti-self-verification gate: pending_verification -> resolved
    if from_status == "pending_verification" and to_status == "resolved":
        if "verification:approve" not in current_user.permissions:
            raise AppError(
                code="FORBIDDEN",
                message="Missing required permission: verification:approve.",
                status_code=403,
            )

        ev_rows = db.execute(
            select(ResolutionEvidence.submitted_by).where(
                ResolutionEvidence.issue_id == issue.id
            )
        ).scalars().all()
        if current_user.user_id in set(ev_rows):
            raise AppError(
                code="SELF_VERIFICATION_FORBIDDEN",
                message="You cannot verify or resolve an issue using resolution evidence you uploaded.",
                status_code=403,
            )

        approved_count = db.execute(
            select(func.count(VerificationRecord.id)).where(
                VerificationRecord.issue_id == issue.id,
                VerificationRecord.decision == "approved",
            )
        ).scalar_one()
        if approved_count < 1:
            raise AppError(
                code="VERIFICATION_RECORD_REQUIRED",
                message="An approved human verification record is required before marking this issue resolved.",
                status_code=409,
            )

    now = datetime.now(timezone.utc)
    issue.status = to_status
    if to_status == "resolved" and issue.resolved_at is None:
        issue.resolved_at = now
    if to_status == "closed" and issue.closed_at is None:
        issue.closed_at = now

    history = IssueStatusHistory(
        issue_id=issue.id,
        from_status=from_status,
        to_status=to_status,
        changed_by=current_user.user_id,
        public_note=clean_public,
        internal_note=clean_internal,
    )
    audit_log = AuditLog(
        actor_id=current_user.user_id,
        actor_role=current_user.role_codes[0] if current_user.role_codes else None,
        action="issue.status_updated",
        entity_type="civic_issues",
        entity_id=issue.id,
        region_id=issue.region_id,
        department_id=issue.current_department_id,
        summary_json={
            "from_status": from_status,
            "to_status": to_status,
            "has_public_note": bool(clean_public),
            "has_internal_note": bool(clean_internal),
        },
    )

    try:
        db.add(history)
        db.add(audit_log)
        if from_status != to_status:
            recipients: list[uuid.UUID] = [issue.reporter_id]
            if issue.assigned_operator_id is not None:
                recipients.append(issue.assigned_operator_id)
            for recipient_id in dict.fromkeys(recipients):
                if recipient_id == current_user.user_id:
                    continue
                notification_service.create_notification(
                    db,
                    recipient_user_id=recipient_id,
                    notification_type="status_updated",
                    title="Status updated",
                    body=(
                        f"Report {issue.reference_code} status changed "
                        f"from '{from_status}' to '{to_status}'."
                    ),
                    issue_id=issue.id,
                    commit=False,
                )
        if commit:
            db.commit()
            db.refresh(issue)
            db.refresh(history)
        else:
            db.flush()
    except Exception as exc:
        if commit:
            db.rollback()
            raise AppError(
                code="STATUS_UPDATE_FAILED",
                message="Could not update issue status. No partial changes were saved.",
                status_code=500,
            ) from exc
        raise

    return issue, history


def transition_issue_status_by_reporter(
    db: Session,
    *,
    issue: CivicIssue,
    to_status: str,
    current_user: AuthContext,
    public_note: Optional[str] = None,
    commit: bool = True,
) -> tuple[CivicIssue, IssueStatusHistory]:
    """Validate and apply a strictly scoped reporter-initiated state transition.

    Allows ONLY:
    - `pending_verification` -> `disputed`
    - `resolved` -> `closed` | `disputed`

    Never allows bypassing Day 9 independent human verification.
    """
    if issue.reporter_id != current_user.user_id:
        raise AppError(
            code="NOT_FOUND",
            message="Civic issue not found.",
            status_code=404,
        )
    if "issue:feedback" not in current_user.permissions:
        raise AppError(
            code="FORBIDDEN",
            message="Missing required permission: issue:feedback.",
            status_code=403,
        )

    from_status = issue.status
    allowed_targets = REPORTER_ALLOWED_TRANSITIONS.get(from_status, frozenset())
    if to_status not in allowed_targets:
        raise AppError(
            code="INVALID_STATUS_TRANSITION",
            message=f"Reporter cannot transition an issue from '{from_status}' to '{to_status}'.",
            status_code=409,
        )

    clean_public = public_note.strip() if public_note else None
    now = datetime.now(timezone.utc)
    issue.status = to_status
    if to_status == "closed" and issue.closed_at is None:
        issue.closed_at = now

    history = IssueStatusHistory(
        issue_id=issue.id,
        from_status=from_status,
        to_status=to_status,
        changed_by=current_user.user_id,
        public_note=clean_public,
        internal_note=None,
    )
    audit_log = AuditLog(
        actor_id=current_user.user_id,
        actor_role=current_user.role_codes[0] if current_user.role_codes else None,
        action="issue.status_updated",
        entity_type="civic_issues",
        entity_id=issue.id,
        region_id=issue.region_id,
        department_id=issue.current_department_id,
        summary_json={
            "from_status": from_status,
            "to_status": to_status,
            "actor_scope": "reporter",
            "has_public_note": bool(clean_public),
            "has_internal_note": False,
        },
    )

    try:
        db.add(history)
        db.add(audit_log)
        if (
            from_status != to_status
            and issue.assigned_operator_id is not None
            and issue.assigned_operator_id != current_user.user_id
        ):
            notification_service.create_notification(
                db,
                recipient_user_id=issue.assigned_operator_id,
                notification_type="status_updated",
                title="Status updated",
                body=(
                    f"Report {issue.reference_code} status changed "
                    f"from '{from_status}' to '{to_status}'."
                ),
                issue_id=issue.id,
                commit=False,
            )
        if commit:
            db.commit()
            db.refresh(issue)
            db.refresh(history)
        else:
            db.flush()
    except Exception as exc:
        if commit:
            db.rollback()
            raise AppError(
                code="STATUS_UPDATE_FAILED",
                message="Could not update issue status. No partial changes were saved.",
                status_code=500,
            ) from exc
        raise

    return issue, history
