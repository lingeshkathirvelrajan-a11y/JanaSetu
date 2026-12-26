"""Citizen feedback and dispute management service (Day 10 Task 1).

Security & Integrity Guarantees:
- Citizen identity (`user_id` / `raised_by`) is derived exclusively from `AuthContext`.
- Non-owners receive HTTP `404` on citizen endpoints to prevent issue enumeration.
- Reporter feedback never modifies `verification_records` and only closes a `resolved`
  issue when `confirm_closure=True` and `is_satisfied` is not `False`.
- Raising a dispute never reverses approved verification records or proves misconduct;
  it records the dispute and moves `pending_verification` / `resolved` -> `disputed`
  strictly through `issue_state_service.transition_issue_status_by_reporter()`.
- Only authorized supervisors/admins (`issue:reopen`, non-`platform_admin`) within the
  issue's department/region scope may review disputes.
- Final dispute decisions (`upheld_reopened` -> `reopened`, `dismissed` -> `closed`)
  delegate status changes to `issue_state_service.transition_issue_status()` and keep
  all prior resolution evidence and verification records completely intact.
- Writes append-only `AuditLog` entries without storing raw private text or secrets.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import AuthContext
from app.models.entities import (
    AuditLog,
    CitizenFeedback,
    CivicIssue,
    Dispute,
    UserProfile,
)
from app.schemas.feedback_dispute import (
    CitizenDisputeListOut,
    CitizenDisputeOut,
    CitizenFeedbackListOut,
    CitizenFeedbackOut,
    CommunityFeedbackCreateRequest,
    CommunityFeedbackCreateResponse,
    CommunityFeedbackListOut,
    CommunityFeedbackSummaryOut,
    DisputeCreateRequest,
    DisputeCreateResponse,
    DisputeReviewRequest,
    DisputeReviewResponse,
    FeedbackCreateRequest,
    FeedbackCreateResponse,
    GovDisputeListOut,
    GovDisputeOut,
    GovIssueDisputeListOut,
)
from app.services import issue_state_service, notification_service, scope_service

FEEDBACK_ELIGIBLE_STATUSES = frozenset({"resolved", "closed"})
DISPUTE_ELIGIBLE_STATUSES = frozenset({"pending_verification", "resolved"})
ACTIVE_DISPUTE_STATUSES = frozenset({"open", "under_review"})
FINAL_DISPUTE_STATUSES = frozenset({"upheld_reopened", "dismissed"})

ALLOWED_DISPUTE_TRANSITIONS: dict[str, frozenset[str]] = {
    "open": frozenset({"under_review", "upheld_reopened", "dismissed"}),
    "under_review": frozenset({"upheld_reopened", "dismissed"}),
    "upheld_reopened": frozenset(),
    "dismissed": frozenset(),
}

DISPUTE_DECISION_TO_ISSUE_STATUS: dict[str, str] = {
    "upheld_reopened": "reopened",
    "dismissed": "closed",
}


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _get_owned_issue_or_404(
    db: Session,
    issue_id: uuid.UUID,
    current_user: AuthContext,
) -> CivicIssue:
    issue = db.execute(
        select(CivicIssue).where(
            CivicIssue.id == issue_id,
            CivicIssue.reporter_id == current_user.user_id,
        )
    ).scalar_one_or_none()
    if issue is None:
        raise AppError(
            code="NOT_FOUND",
            message="Civic issue not found.",
            status_code=404,
        )
    return issue


def _require_dispute_reviewer_role(user: AuthContext) -> None:
    if scope_service.is_platform_admin_only(user):
        raise AppError(
            code="FORBIDDEN",
            message="Platform Admin technical role is not authorized to review citizen disputes.",
            status_code=403,
        )
    if not (set(user.role_codes) & issue_state_service.SUPERVISOR_AND_ADMIN_ROLES):
        raise AppError(
            code="FORBIDDEN",
            message="Your role is not authorized to review citizen disputes.",
            status_code=403,
        )
    if "issue:reopen" not in user.permissions:
        raise AppError(
            code="FORBIDDEN",
            message="Missing required permission: issue:reopen.",
            status_code=403,
        )


def _to_feedback_out(fb: CitizenFeedback) -> CitizenFeedbackOut:
    return CitizenFeedbackOut(
        id=fb.id,
        issue_id=fb.issue_id,
        feedback_type=fb.feedback_type,
        rating=fb.rating,
        is_satisfied=fb.is_satisfied,
        comment=fb.comment,
        created_at=_ensure_utc(fb.created_at),
    )


def _to_citizen_dispute_out(d: Dispute) -> CitizenDisputeOut:
    return CitizenDisputeOut(
        id=d.id,
        issue_id=d.issue_id,
        reason_code=d.reason_code,
        description=d.description,
        status=d.status,
        resolution_note=d.resolution_note,
        created_at=_ensure_utc(d.created_at),
        resolved_at=_ensure_utc(d.resolved_at) if d.resolved_at else None,
    )


def _to_gov_dispute_out(
    d: Dispute,
    issue: CivicIssue,
    reviewer_name: Optional[str],
) -> GovDisputeOut:
    return GovDisputeOut(
        id=d.id,
        issue_id=d.issue_id,
        issue_reference_code=issue.reference_code,
        issue_title=issue.title,
        issue_status=issue.status,
        department_id=issue.current_department_id,
        region_id=issue.region_id,
        reason_code=d.reason_code,
        description=d.description,
        status=d.status,
        reviewed_by=d.reviewed_by,
        reviewer_name=reviewer_name,
        resolution_note=d.resolution_note,
        created_at=_ensure_utc(d.created_at),
        resolved_at=_ensure_utc(d.resolved_at) if d.resolved_at else None,
    )


# ---------------------------------------------------------------------------
# Citizen Feedback Workflow
# ---------------------------------------------------------------------------

def submit_reporter_feedback(
    db: Session,
    issue_id: uuid.UUID,
    payload: FeedbackCreateRequest,
    current_user: AuthContext,
) -> FeedbackCreateResponse:
    """Record reporter feedback for an eligible owned issue (optional `resolved -> closed`)."""
    issue = _get_owned_issue_or_404(db, issue_id, current_user)

    if issue.status not in FEEDBACK_ELIGIBLE_STATUSES:
        raise AppError(
            code="INVALID_ISSUE_STATUS",
            message=(
                f"Feedback can only be submitted for 'resolved' or 'closed' issues "
                f"(current status: '{issue.status}')."
            ),
            status_code=409,
        )

    existing = db.execute(
        select(CitizenFeedback.id).where(
            CitizenFeedback.issue_id == issue.id,
            CitizenFeedback.user_id == current_user.user_id,
            CitizenFeedback.feedback_type == "reporter",
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise AppError(
            code="DUPLICATE_FEEDBACK",
            message="You have already submitted reporter feedback for this issue.",
            status_code=409,
        )

    previous_status = issue.status
    should_close = False
    if payload.confirm_closure:
        if issue.status != "resolved":
            raise AppError(
                code="INVALID_ISSUE_STATUS",
                message="Closure confirmation is only valid when the issue status is 'resolved'.",
                status_code=409,
            )
        if payload.is_satisfied is False:
            raise AppError(
                code="CLOSURE_REQUIRES_SATISFACTION",
                message="Cannot close an issue marked as dissatisfied. Raise a dispute instead.",
                status_code=400,
            )
        should_close = True

    feedback = CitizenFeedback(
        issue_id=issue.id,
        user_id=current_user.user_id,  # Exclusively from authenticated session
        feedback_type="reporter",
        rating=payload.rating,
        is_satisfied=payload.is_satisfied,
        comment=payload.comment,
    )

    try:
        db.add(feedback)
        db.flush()

        if should_close:
            issue_state_service.transition_issue_status_by_reporter(
                db,
                issue=issue,
                to_status="closed",
                current_user=current_user,
                public_note="Reporter confirmed satisfaction and closed the issue.",
                commit=False,
            )

        audit_log = AuditLog(
            actor_id=current_user.user_id,
            actor_role=current_user.role_codes[0] if current_user.role_codes else None,
            action="issue.feedback_submitted",
            entity_type="citizen_feedback",
            entity_id=feedback.id,
            region_id=issue.region_id,
            department_id=issue.current_department_id,
            summary_json={
                "feedback_id": str(feedback.id),
                "issue_id": str(issue.id),
                "feedback_type": "reporter",
                "rating": payload.rating,
                "is_satisfied": payload.is_satisfied,
                "has_comment": bool(payload.comment),
                "comment_length": len(payload.comment) if payload.comment else 0,
                "confirmed_closure": should_close,
            },
        )
        db.add(audit_log)
        db.commit()
        db.refresh(feedback)
        db.refresh(issue)
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            code="DUPLICATE_FEEDBACK",
            message="You have already submitted reporter feedback for this issue.",
            status_code=409,
        ) from exc
    except AppError:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise AppError(
            code="FEEDBACK_FAILED",
            message="Could not save feedback. No partial changes were made.",
            status_code=500,
        ) from exc

    return FeedbackCreateResponse(
        feedback=_to_feedback_out(feedback),
        issue_id=issue.id,
        reference_code=issue.reference_code,
        previous_issue_status=previous_status,
        new_issue_status=issue.status,
        status_changed=issue.status != previous_status,
    )


def list_my_issue_feedback(
    db: Session,
    issue_id: uuid.UUID,
    current_user: AuthContext,
) -> CitizenFeedbackListOut:
    """Return feedback submitted by the authenticated reporter for their owned issue."""
    issue = _get_owned_issue_or_404(db, issue_id, current_user)
    rows = db.execute(
        select(CitizenFeedback)
        .where(
            CitizenFeedback.issue_id == issue.id,
            CitizenFeedback.user_id == current_user.user_id,
        )
        .order_by(CitizenFeedback.created_at.asc(), CitizenFeedback.id.asc())
    ).scalars().all()
    return CitizenFeedbackListOut(
        issue_id=issue.id,
        items=[_to_feedback_out(fb) for fb in rows],
    )


# ---------------------------------------------------------------------------
# Independent Community Feedback Workflow (Day 10 Task 2)
# ---------------------------------------------------------------------------

def _get_public_issue_or_404(db: Session, issue_id: uuid.UUID) -> CivicIssue:
    """Return a public civic issue, or 404 for nonexistent/private issues (anti-enumeration)."""
    issue = db.execute(
        select(CivicIssue).where(
            CivicIssue.id == issue_id,
            CivicIssue.is_public.is_(True),
        )
    ).scalar_one_or_none()
    if issue is None:
        raise AppError(
            code="NOT_FOUND",
            message="Civic issue not found.",
            status_code=404,
        )
    return issue


def _require_citizen_role(current_user: AuthContext) -> None:
    if "citizen" not in current_user.role_codes:
        raise AppError(
            code="FORBIDDEN",
            message="Only registered citizens may submit or view community feedback.",
            status_code=403,
        )


def _compute_community_summary(rows: list[CitizenFeedback]) -> CommunityFeedbackSummaryOut:
    ratings = [r.rating for r in rows if r.rating is not None]
    avg_rating = round(sum(ratings) / len(ratings), 2) if ratings else None
    satisfied = sum(1 for r in rows if r.is_satisfied is True)
    dissatisfied = sum(1 for r in rows if r.is_satisfied is False)
    return CommunityFeedbackSummaryOut(
        total_count=len(rows),
        average_rating=avg_rating,
        satisfied_count=satisfied,
        dissatisfied_count=dissatisfied,
    )


def submit_community_feedback(
    db: Session,
    issue_id: uuid.UUID,
    payload: CommunityFeedbackCreateRequest,
    current_user: AuthContext,
) -> CommunityFeedbackCreateResponse:
    """Record independent community feedback on a publicly resolved or closed issue.

    Never modifies issue status, verification records, disputes, or reporter feedback.
    Blocks the original reporter from counting as an independent community participant.
    """
    _require_citizen_role(current_user)
    issue = _get_public_issue_or_404(db, issue_id)

    if issue.status not in FEEDBACK_ELIGIBLE_STATUSES:
        raise AppError(
            code="INVALID_ISSUE_STATUS",
            message=(
                f"Community feedback is only available for publicly 'resolved' or 'closed' issues "
                f"(current status: '{issue.status}')."
            ),
            status_code=409,
        )

    if issue.reporter_id == current_user.user_id:
        raise AppError(
            code="FORBIDDEN_SELF_COMMUNITY_FEEDBACK",
            message="The original reporter cannot submit independent community feedback on their own issue.",
            status_code=403,
        )

    existing = db.execute(
        select(CitizenFeedback.id).where(
            CitizenFeedback.issue_id == issue.id,
            CitizenFeedback.user_id == current_user.user_id,
            CitizenFeedback.feedback_type == "community",
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise AppError(
            code="DUPLICATE_COMMUNITY_FEEDBACK",
            message="You have already submitted community feedback for this issue.",
            status_code=409,
        )

    now = datetime.now(timezone.utc)
    feedback = CitizenFeedback(
        issue_id=issue.id,
        user_id=current_user.user_id,  # Exclusively from authenticated session
        feedback_type="community",     # Forced server-side
        rating=payload.rating,
        is_satisfied=payload.is_satisfied,
        comment=payload.comment,
        created_at=now,
    )

    try:
        db.add(feedback)
        db.flush()

        audit_log = AuditLog(
            actor_id=current_user.user_id,
            actor_role=current_user.role_codes[0] if current_user.role_codes else None,
            action="issue.community_feedback_submitted",
            entity_type="citizen_feedback",
            entity_id=feedback.id,
            region_id=issue.region_id,
            department_id=issue.current_department_id,
            summary_json={
                "feedback_id": str(feedback.id),
                "issue_id": str(issue.id),
                "feedback_type": "community",
                "rating": payload.rating,
                "is_satisfied": payload.is_satisfied,
                "has_comment": bool(payload.comment),
                "comment_length": len(payload.comment) if payload.comment else 0,
                "submitted_at": now.isoformat(),
            },
        )
        db.add(audit_log)
        db.commit()
        db.refresh(feedback)
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            code="DUPLICATE_COMMUNITY_FEEDBACK",
            message="You have already submitted community feedback for this issue.",
            status_code=409,
        ) from exc
    except AppError:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise AppError(
            code="COMMUNITY_FEEDBACK_FAILED",
            message="Could not save community feedback. No partial changes were made.",
            status_code=500,
        ) from exc

    return CommunityFeedbackCreateResponse(
        feedback=_to_feedback_out(feedback),
        issue_id=issue.id,
        reference_code=issue.reference_code,
        issue_status=issue.status,
    )


def list_community_feedback(
    db: Session,
    issue_id: uuid.UUID,
    current_user: AuthContext,
) -> CommunityFeedbackListOut:
    """Return privacy-safe community feedback records and summary for an eligible public issue."""
    _require_citizen_role(current_user)
    issue = _get_public_issue_or_404(db, issue_id)

    if issue.status not in FEEDBACK_ELIGIBLE_STATUSES:
        raise AppError(
            code="INVALID_ISSUE_STATUS",
            message=(
                f"Community feedback is only available for publicly 'resolved' or 'closed' issues "
                f"(current status: '{issue.status}')."
            ),
            status_code=409,
        )

    rows = list(
        db.execute(
            select(CitizenFeedback)
            .where(
                CitizenFeedback.issue_id == issue.id,
                CitizenFeedback.feedback_type == "community",
            )
            .order_by(CitizenFeedback.created_at.asc(), CitizenFeedback.id.asc())
        ).scalars().all()
    )
    return CommunityFeedbackListOut(
        issue_id=issue.id,
        reference_code=issue.reference_code,
        summary=_compute_community_summary(rows),
        items=[_to_feedback_out(fb) for fb in rows],
    )


# ---------------------------------------------------------------------------
# Citizen Dispute Workflow
# ---------------------------------------------------------------------------

def create_citizen_dispute(
    db: Session,
    issue_id: uuid.UUID,
    payload: DisputeCreateRequest,
    current_user: AuthContext,
) -> DisputeCreateResponse:
    """Raise a dispute on an owned `pending_verification` or `resolved` issue."""
    issue = _get_owned_issue_or_404(db, issue_id, current_user)

    # Check active dispute first so duplicate attempts return the most specific 409 error
    active_dispute = db.execute(
        select(Dispute.id).where(
            Dispute.issue_id == issue.id,
            Dispute.status.in_(ACTIVE_DISPUTE_STATUSES),
        )
    ).scalar_one_or_none()
    if active_dispute is not None:
        raise AppError(
            code="ACTIVE_DISPUTE_EXISTS",
            message="An active dispute is already open or under review for this issue.",
            status_code=409,
        )

    if issue.status not in DISPUTE_ELIGIBLE_STATUSES:
        raise AppError(
            code="INVALID_ISSUE_STATUS",
            message=(
                f"Disputes can only be raised for 'pending_verification' or 'resolved' issues "
                f"(current status: '{issue.status}')."
            ),
            status_code=409,
        )

    previous_status = issue.status
    dispute = Dispute(
        issue_id=issue.id,
        raised_by=current_user.user_id,  # Exclusively from authenticated session
        reason_code=payload.reason_code,
        description=payload.description,
        status="open",
    )

    try:
        db.add(dispute)
        db.flush()

        issue_state_service.transition_issue_status_by_reporter(
            db,
            issue=issue,
            to_status="disputed",
            current_user=current_user,
            public_note=f"Citizen raised a dispute ({payload.reason_code}). Pending supervisor review.",
            commit=False,
        )

        audit_log = AuditLog(
            actor_id=current_user.user_id,
            actor_role=current_user.role_codes[0] if current_user.role_codes else None,
            action="dispute.created",
            entity_type="disputes",
            entity_id=dispute.id,
            region_id=issue.region_id,
            department_id=issue.current_department_id,
            summary_json={
                "dispute_id": str(dispute.id),
                "issue_id": str(issue.id),
                "reason_code": payload.reason_code,
                "from_issue_status": previous_status,
                "to_issue_status": "disputed",
                "description_length": len(payload.description),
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
                notification_type="dispute_created",
                title="Dispute raised",
                body=(
                    f"A dispute ({payload.reason_code}) was raised "
                    f"for report {issue.reference_code}."
                ),
                issue_id=issue.id,
                commit=False,
            )
        db.commit()
        db.refresh(dispute)
        db.refresh(issue)
    except AppError:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise AppError(
            code="DISPUTE_CREATE_FAILED",
            message="Could not create dispute. No partial changes were made.",
            status_code=500,
        ) from exc

    return DisputeCreateResponse(
        dispute=_to_citizen_dispute_out(dispute),
        issue_id=issue.id,
        reference_code=issue.reference_code,
        previous_issue_status=previous_status,
        new_issue_status=issue.status,
    )


def list_my_issue_disputes(
    db: Session,
    issue_id: uuid.UUID,
    current_user: AuthContext,
) -> CitizenDisputeListOut:
    """Return dispute history for an owned issue (citizen-safe fields only)."""
    issue = _get_owned_issue_or_404(db, issue_id, current_user)
    rows = db.execute(
        select(Dispute)
        .where(Dispute.issue_id == issue.id)
        .order_by(Dispute.created_at.asc(), Dispute.id.asc())
    ).scalars().all()
    return CitizenDisputeListOut(
        issue_id=issue.id,
        items=[_to_citizen_dispute_out(d) for d in rows],
    )


# ---------------------------------------------------------------------------
# Government Dispute Queue & Review Workflow
# ---------------------------------------------------------------------------

def list_gov_disputes(
    db: Session,
    current_user: AuthContext,
    *,
    dispute_status: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
) -> GovDisputeListOut:
    """List disputes strictly within the caller's department/regional scope."""
    if scope_service.is_platform_admin_only(current_user):
        raise AppError(
            code="FORBIDDEN",
            message="Platform Admin technical role is not authorized to view individual citizen disputes.",
            status_code=403,
        )

    scope = scope_service.resolve_gov_issue_scope(db, current_user)

    base_stmt = (
        select(Dispute, CivicIssue, UserProfile.full_name)
        .join(CivicIssue, CivicIssue.id == Dispute.issue_id)
        .outerjoin(UserProfile, UserProfile.user_id == Dispute.reviewed_by)
    )
    count_stmt = select(func.count(Dispute.id)).join(CivicIssue, CivicIssue.id == Dispute.issue_id)

    base_stmt = scope_service.apply_issue_scope(base_stmt, scope)
    count_stmt = scope_service.apply_issue_scope(count_stmt, scope)

    if dispute_status:
        base_stmt = base_stmt.where(Dispute.status == dispute_status)
        count_stmt = count_stmt.where(Dispute.status == dispute_status)

    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(
        base_stmt.order_by(Dispute.created_at.desc(), Dispute.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()

    items = [_to_gov_dispute_out(d, iss, reviewer_name) for d, iss, reviewer_name in rows]
    return GovDisputeListOut(items=items, total=total, limit=limit, offset=offset)


def list_gov_issue_disputes(
    db: Session,
    issue_id: uuid.UUID,
    current_user: AuthContext,
) -> GovIssueDisputeListOut:
    """Return dispute history for a single scoped issue (blocked for `platform_admin`-only)."""
    if scope_service.is_platform_admin_only(current_user):
        raise AppError(
            code="FORBIDDEN",
            message="Platform Admin technical role is not authorized to view individual citizen disputes.",
            status_code=403,
        )

    scope = scope_service.resolve_gov_issue_scope(db, current_user)
    issue = scope_service.get_scoped_issue_or_404(db, issue_id, scope)

    rows = db.execute(
        select(Dispute, UserProfile.full_name)
        .outerjoin(UserProfile, UserProfile.user_id == Dispute.reviewed_by)
        .where(Dispute.issue_id == issue.id)
        .order_by(Dispute.created_at.asc(), Dispute.id.asc())
    ).all()
    items = [_to_gov_dispute_out(d, issue, reviewer_name) for d, reviewer_name in rows]
    return GovIssueDisputeListOut(issue_id=issue.id, items=items)


def review_dispute(
    db: Session,
    issue_id: uuid.UUID,
    dispute_id: uuid.UUID,
    payload: DisputeReviewRequest,
    current_user: AuthContext,
) -> DisputeReviewResponse:
    """Review a scoped dispute and apply valid state-machine transition atomically."""
    _require_dispute_reviewer_role(current_user)

    scope = scope_service.resolve_gov_issue_scope(db, current_user)
    issue = scope_service.get_scoped_issue_or_404(db, issue_id, scope)

    dispute = db.execute(
        select(Dispute).where(
            Dispute.id == dispute_id,
            Dispute.issue_id == issue.id,
        )
    ).scalar_one_or_none()
    if dispute is None:
        raise AppError(
            code="NOT_FOUND",
            message="Dispute not found for this issue.",
            status_code=404,
        )

    if dispute.status in FINAL_DISPUTE_STATUSES:
        raise AppError(
            code="DISPUTE_ALREADY_RESOLVED",
            message=f"Dispute has already been finalized with status '{dispute.status}'.",
            status_code=409,
        )

    allowed_targets = ALLOWED_DISPUTE_TRANSITIONS.get(dispute.status, frozenset())
    if payload.decision not in allowed_targets:
        raise AppError(
            code="INVALID_DISPUTE_TRANSITION",
            message=f"Cannot transition dispute from '{dispute.status}' to '{payload.decision}'.",
            status_code=409,
        )

    if issue.status != "disputed":
        raise AppError(
            code="INVALID_ISSUE_STATUS",
            message=(
                f"Issue must be in 'disputed' status to record a dispute review "
                f"(current status: '{issue.status}')."
            ),
            status_code=409,
        )

    previous_dispute_status = dispute.status
    previous_issue_status = issue.status
    now = datetime.now(timezone.utc)
    actor_role = current_user.role_codes[0] if current_user.role_codes else None

    dispute.status = payload.decision
    dispute.reviewed_by = current_user.user_id  # Exclusively from authenticated session
    dispute.resolution_note = payload.resolution_note
    if payload.decision in FINAL_DISPUTE_STATUSES:
        dispute.resolved_at = now

    try:
        target_issue_status = DISPUTE_DECISION_TO_ISSUE_STATUS.get(payload.decision)
        if target_issue_status is not None:
            public_note = (
                f"Dispute upheld and issue reopened: {payload.resolution_note}"
                if payload.decision == "upheld_reopened"
                else f"Dispute dismissed after review: {payload.resolution_note}"
            )
            issue_state_service.transition_issue_status(
                db,
                issue=issue,
                to_status=target_issue_status,
                current_user=current_user,
                public_note=public_note,
                commit=False,
            )

        audit_action = (
            "dispute.decision_recorded"
            if payload.decision in FINAL_DISPUTE_STATUSES
            else "dispute.reviewed"
        )
        audit_log = AuditLog(
            actor_id=current_user.user_id,
            actor_role=actor_role,
            action=audit_action,
            entity_type="disputes",
            entity_id=dispute.id,
            region_id=issue.region_id,
            department_id=issue.current_department_id,
            summary_json={
                "dispute_id": str(dispute.id),
                "issue_id": str(issue.id),
                "previous_dispute_status": previous_dispute_status,
                "new_dispute_status": payload.decision,
                "from_issue_status": previous_issue_status,
                "to_issue_status": issue.status,
                "resolution_note_length": len(payload.resolution_note),
            },
        )
        db.add(audit_log)
        if issue.reporter_id != current_user.user_id:
            notification_service.create_notification(
                db,
                recipient_user_id=issue.reporter_id,
                notification_type="dispute_reviewed",
                title="Dispute review updated",
                body=(
                    f"Your dispute for report {issue.reference_code} "
                    f"was updated to '{payload.decision}'."
                ),
                issue_id=issue.id,
                commit=False,
            )
        db.commit()
        db.refresh(dispute)
        db.refresh(issue)
    except AppError:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise AppError(
            code="DISPUTE_REVIEW_FAILED",
            message="Could not save dispute review. No partial changes were made.",
            status_code=500,
        ) from exc

    profile = db.get(UserProfile, current_user.user_id)
    reviewer_name = profile.full_name if profile else current_user.full_name
    return DisputeReviewResponse(
        dispute=_to_gov_dispute_out(dispute, issue, reviewer_name),
        issue_id=issue.id,
        reference_code=issue.reference_code,
        previous_issue_status=previous_issue_status,
        new_issue_status=issue.status,
    )
