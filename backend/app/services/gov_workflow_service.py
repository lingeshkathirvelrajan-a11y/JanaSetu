"""Government supervisor & administrative workflow services (Day 8 Task 3).

Covers:
- Scoped department/operator lookup dropdowns.
- Transactional issue assignment and reassignment (`issue_assignments` + `audit_logs`).
- Duplicate / related issue review (`confirm` / `dismiss`), with priority recalculation
  via `priority_service.recalculate_issue_priority()` strictly on confirmed `duplicate_of`.
- Priority override preserving `original_calculated` inside `priority_breakdown` JSON.
- Official public replies & `notes:view_internal`-gated internal staff notes.
- Scoped government analytics summary (safe redacted aggregates for `platform_admin`).
"""

from __future__ import annotations

import copy
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import AuthContext
from app.models.entities import (
    AuditLog,
    CivicIssue,
    Department,
    IssueAssignment,
    IssueCategory,
    IssueCommunication,
    IssueRelation,
    Role,
    User,
    UserProfile,
    UserRole,
)
from app.schemas.gov import (
    CategoryCountOut,
    GovAnalyticsSummaryOut,
    GovAssignOut,
    GovAssignRequest,
    GovDepartmentOptionOut,
    GovMessageCreateRequest,
    GovMessageListOut,
    GovMessageOut,
    GovOperatorOptionOut,
    GovPriorityOverrideOut,
    GovPriorityOverrideRequest,
    GovRelationListOut,
    GovRelationOut,
    GovRelationReviewOut,
    GovRelationReviewRequest,
    OperatorWorkloadOut,
)
from app.services import (
    notification_service,
    priority_service,
    scope_service,
)

ASSIGNABLE_STAFF_ROLES = frozenset({"dept_operator", "dept_supervisor"})
OPEN_WORKLOAD_STATUSES = (
    "submitted",
    "under_review",
    "assigned",
    "in_progress",
    "pending_verification",
    "disputed",
    "reopened",
)


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _require_operational_supervisor(user: AuthContext, action_label: str) -> None:
    """Explicitly block `platform_admin`-only and non-operational roles from mutations."""
    if scope_service.is_platform_admin_only(user):
        raise AppError(
            code="FORBIDDEN",
            message=f"Platform Admin technical role is not authorized to {action_label}.",
            status_code=403,
        )
    if not (set(user.role_codes) & scope_service.OPERATIONAL_GOV_ROLES):
        raise AppError(
            code="FORBIDDEN",
            message=f"Your role is not authorized to {action_label}.",
            status_code=403,
        )


def _build_staff_sender_label(user: AuthContext) -> str:
    if not user.roles:
        return "Government Staff (Simulated)"
    primary = user.roles[0]
    role_name = str(primary.get("role_name") or "Government Staff")
    dept_name = primary.get("department_name")
    if dept_name:
        return f"{role_name} — {dept_name}"
    return role_name


def _validate_target_department_scope(
    db: Session,
    scope: scope_service.IssueScopeFilter,
    target_department_id: uuid.UUID,
) -> Department:
    dept = db.get(Department, target_department_id)
    if dept is None or not dept.is_active:
        raise AppError(
            code="INVALID_DEPARTMENT",
            message="Target department does not exist or is inactive.",
            status_code=400,
        )
    if not scope.is_national_unrestricted and not scope.has_unrestricted_departments:
        if scope.allowed_department_ids is None or target_department_id not in scope.allowed_department_ids:
            raise AppError(
                code="FORBIDDEN_DEPARTMENT_SCOPE",
                message="You are not authorized to assign issues to the target department.",
                status_code=403,
            )
    return dept


# ---------------------------------------------------------------------------
# Scoped Lookups (Departments & Operators)
# ---------------------------------------------------------------------------

def list_scoped_departments(
    db: Session,
    current_user: AuthContext,
) -> list[GovDepartmentOptionOut]:
    _require_operational_supervisor(current_user, "list assignment departments")
    scope = scope_service.resolve_gov_issue_scope(db, current_user)

    stmt = select(Department).where(Department.is_active.is_(True)).order_by(Department.name_en.asc())
    if not scope.is_national_unrestricted and not scope.has_unrestricted_departments:
        if not scope.allowed_department_ids:
            return []
        stmt = stmt.where(Department.id.in_(scope.allowed_department_ids))

    rows = db.execute(stmt).scalars().all()
    return [
        GovDepartmentOptionOut(
            id=d.id,
            code=d.code,
            name_en=d.name_en,
            region_id=d.region_id,
            is_simulated=d.is_simulated,
        )
        for d in rows
    ]


def list_scoped_operators(
    db: Session,
    current_user: AuthContext,
    department_id: Optional[uuid.UUID] = None,
) -> list[GovOperatorOptionOut]:
    _require_operational_supervisor(current_user, "list department operators")
    scope = scope_service.resolve_gov_issue_scope(db, current_user)

    if department_id is not None:
        _validate_target_department_scope(db, scope, department_id)

    stmt = (
        select(User, UserProfile, Role, Department)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .join(Department, Department.id == UserRole.department_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .where(
            User.is_active.is_(True),
            UserRole.is_active.is_(True),
            Department.is_active.is_(True),
            Role.code.in_(ASSIGNABLE_STAFF_ROLES),
        )
        .order_by(Department.name_en.asc(), UserProfile.full_name.asc())
    )

    if department_id is not None:
        stmt = stmt.where(Department.id == department_id)
    elif not scope.is_national_unrestricted and not scope.has_unrestricted_departments:
        if not scope.allowed_department_ids:
            return []
        stmt = stmt.where(Department.id.in_(scope.allowed_department_ids))

    rows = db.execute(stmt).all()
    results: list[GovOperatorOptionOut] = []
    seen: set[tuple[uuid.UUID, uuid.UUID]] = set()
    for user, profile, role, dept in rows:
        key = (user.id, dept.id)
        if key in seen:
            continue
        seen.add(key)
        results.append(
            GovOperatorOptionOut(
                user_id=user.id,
                full_name=profile.full_name if profile else "Department Staff",
                role_code=role.code,
                department_id=dept.id,
                department_name=dept.name_en,
            )
        )
    return results


# ---------------------------------------------------------------------------
# Issue Assignment & Reassignment
# ---------------------------------------------------------------------------

def assign_gov_issue(
    db: Session,
    issue_id: uuid.UUID,
    payload: GovAssignRequest,
    current_user: AuthContext,
) -> GovAssignOut:
    _require_operational_supervisor(current_user, "assign or reassign issues")
    if payload.to_department_id is None and payload.to_operator_id is None:
        raise AppError(
            code="ASSIGNMENT_TARGET_REQUIRED",
            message="Provide at least a target department or target operator.",
            status_code=400,
        )

    scope = scope_service.resolve_gov_issue_scope(db, current_user)
    issue = scope_service.get_scoped_issue_or_404(db, issue_id, scope)

    target_dept_id = payload.to_department_id or issue.current_department_id
    if target_dept_id is None:
        raise AppError(
            code="DEPARTMENT_REQUIRED",
            message="A target department must be specified for an unassigned manual-triage issue.",
            status_code=400,
        )

    target_dept = _validate_target_department_scope(db, scope, target_dept_id)

    target_operator_name: Optional[str] = None
    if payload.to_operator_id is not None:
        op_user = db.get(User, payload.to_operator_id)
        if op_user is None or not op_user.is_active:
            raise AppError(
                code="INVALID_OPERATOR",
                message="Target operator does not exist or is inactive.",
                status_code=400,
            )
        op_role_match = db.execute(
            select(UserRole)
            .join(Role, Role.id == UserRole.role_id)
            .where(
                UserRole.user_id == op_user.id,
                UserRole.is_active.is_(True),
                UserRole.department_id == target_dept.id,
                Role.code.in_(ASSIGNABLE_STAFF_ROLES),
            )
        ).first()
        if op_role_match is None:
            raise AppError(
                code="CROSS_DEPARTMENT_OPERATOR",
                message="Target operator does not hold an active staff role in the target department.",
                status_code=400,
            )
        op_profile = db.get(UserProfile, op_user.id)
        target_operator_name = op_profile.full_name if op_profile else "Department Staff"

    from_dept_id = issue.current_department_id
    from_op_id = issue.assigned_operator_id
    if from_dept_id is None:
        assignment_type = "manual_assign"
    elif from_dept_id != target_dept.id or (from_op_id is not None and from_op_id != payload.to_operator_id):
        assignment_type = "reassignment"
    else:
        assignment_type = "manual_assign"

    issue.current_department_id = target_dept.id
    issue.local_body_id = target_dept.local_body_id
    if payload.to_operator_id is not None:
        issue.assigned_operator_id = payload.to_operator_id
    elif from_dept_id != target_dept.id:
        # Moving across departments clears the old department's operator
        issue.assigned_operator_id = None

    assignment = IssueAssignment(
        issue_id=issue.id,
        from_department_id=from_dept_id,
        to_department_id=target_dept.id,
        from_operator_id=from_op_id,
        to_operator_id=issue.assigned_operator_id,
        assigned_by=current_user.user_id,  # Exclusively from authenticated JWT/context
        assignment_type=assignment_type,
        reason=payload.reason,
    )
    audit_log = AuditLog(
        actor_id=current_user.user_id,
        actor_role=current_user.role_codes[0] if current_user.role_codes else None,
        action="issue.assigned",
        entity_type="civic_issues",
        entity_id=issue.id,
        region_id=issue.region_id,
        department_id=target_dept.id,
        summary_json={
            "assignment_type": assignment_type,
            "from_department_id": str(from_dept_id) if from_dept_id else None,
            "to_department_id": str(target_dept.id),
            "from_operator_id": str(from_op_id) if from_op_id else None,
            "to_operator_id": str(issue.assigned_operator_id) if issue.assigned_operator_id else None,
            "reason": payload.reason,
        },
    )

    try:
        db.add(assignment)
        db.flush()
        db.add(audit_log)
        dept_changed = from_dept_id != target_dept.id
        op_changed = from_op_id != issue.assigned_operator_id
        if dept_changed or op_changed:
            recipient_ids: list[uuid.UUID] = []
            if op_changed and issue.assigned_operator_id is not None:
                recipient_ids.append(issue.assigned_operator_id)
            if issue.reporter_id is not None:
                recipient_ids.append(issue.reporter_id)
            for recipient_id in dict.fromkeys(recipient_ids):
                body = (
                    f"Report {issue.reference_code} has been assigned to you."
                    if recipient_id == issue.assigned_operator_id and op_changed
                    else f"Assignment updated for report {issue.reference_code}."
                )
                notification_service.create_notification(
                    db,
                    recipient_user_id=recipient_id,
                    notification_type="issue_assigned",
                    title="Issue assigned",
                    body=body,
                    issue_id=issue.id,
                    commit=False,
                )
        db.commit()
        db.refresh(assignment)
    except Exception as exc:
        db.rollback()
        raise AppError(
            code="ASSIGNMENT_FAILED",
            message="Could not save the issue assignment. No partial changes were made.",
            status_code=500,
        ) from exc

    return GovAssignOut(
        issue_id=issue.id,
        reference_code=issue.reference_code,
        assignment_id=assignment.id,
        assignment_type=assignment.assignment_type,
        from_department_id=assignment.from_department_id,
        to_department_id=assignment.to_department_id,
        to_department_name=target_dept.name_en,
        from_operator_id=assignment.from_operator_id,
        to_operator_id=assignment.to_operator_id,
        to_operator_name=target_operator_name,
        reason=assignment.reason or payload.reason,
        created_at=_ensure_utc(assignment.created_at),
    )


# ---------------------------------------------------------------------------
# Duplicate / Related Issue Review
# ---------------------------------------------------------------------------

def list_gov_issue_relations(
    db: Session,
    issue_id: uuid.UUID,
    current_user: AuthContext,
) -> GovRelationListOut:
    _require_operational_supervisor(current_user, "view duplicate relations")
    scope = scope_service.resolve_gov_issue_scope(db, current_user)
    issue = scope_service.get_scoped_issue_or_404(db, issue_id, scope)

    rels = db.execute(
        select(IssueRelation)
        .where(
            or_(
                IssueRelation.source_issue_id == issue.id,
                IssueRelation.related_issue_id == issue.id,
            )
        )
        .order_by(IssueRelation.created_at.desc())
    ).scalars().all()

    items: list[GovRelationOut] = []
    for rel in rels:
        if rel.source_issue_id == issue.id:
            direction = "outgoing"
            counterparty_id = rel.related_issue_id
        else:
            direction = "incoming"
            counterparty_id = rel.source_issue_id

        # Hide relations whose counterparty lies outside caller's authorized scope
        cp_stmt = scope_service.apply_issue_scope(
            select(CivicIssue).where(CivicIssue.id == counterparty_id), scope
        )
        counterparty = db.execute(cp_stmt).scalar_one_or_none()
        if counterparty is None:
            continue

        items.append(
            GovRelationOut(
                id=rel.id,
                direction=direction,
                relation_type=rel.relation_type,
                status=rel.status,
                similarity_score=float(rel.similarity_score) if rel.similarity_score is not None else None,
                distance_meters=float(rel.distance_meters) if rel.distance_meters is not None else None,
                source_issue_id=rel.source_issue_id,
                related_issue_id=rel.related_issue_id,
                counterparty_issue_id=counterparty.id,
                counterparty_reference_code=counterparty.reference_code,
                counterparty_title=counterparty.title,
                counterparty_status=counterparty.status,
                reviewed_by=rel.reviewed_by,
                created_at=_ensure_utc(rel.created_at),
            )
        )
    return GovRelationListOut(issue_id=issue.id, items=items)


def review_gov_issue_relation(
    db: Session,
    issue_id: uuid.UUID,
    relation_id: uuid.UUID,
    payload: GovRelationReviewRequest,
    current_user: AuthContext,
) -> GovRelationReviewOut:
    _require_operational_supervisor(current_user, "review duplicate relations")
    scope = scope_service.resolve_gov_issue_scope(db, current_user)
    issue = scope_service.get_scoped_issue_or_404(db, issue_id, scope)

    rel = db.execute(
        select(IssueRelation).where(
            IssueRelation.id == relation_id,
            or_(
                IssueRelation.source_issue_id == issue.id,
                IssueRelation.related_issue_id == issue.id,
            ),
        )
    ).scalar_one_or_none()
    if rel is None:
        raise AppError(
            code="NOT_FOUND",
            message="Issue relation not found.",
            status_code=404,
        )

    counterparty_id = (
        rel.related_issue_id if rel.source_issue_id == issue.id else rel.source_issue_id
    )
    cp_stmt = scope_service.apply_issue_scope(
        select(CivicIssue).where(CivicIssue.id == counterparty_id), scope
    )
    if db.execute(cp_stmt).scalar_one_or_none() is None:
        raise AppError(
            code="FORBIDDEN_RELATED_SCOPE",
            message="Both related issues must be within your authorized scope to review this link.",
            status_code=403,
        )

    if rel.status != "suggested":
        raise AppError(
            code="RELATION_ALREADY_REVIEWED",
            message=f"This relation has already been marked '{rel.status}' and cannot be re-reviewed.",
            status_code=409,
        )

    previous_status = rel.status
    rel.status = payload.decision
    rel.reviewed_by = current_user.user_id

    priority_recalculated = False
    canonical_issue_id: Optional[uuid.UUID] = None
    canonical_score: Optional[float] = None
    canonical_level: Optional[str] = None

    try:
        db.flush()  # Ensure count_confirmed_duplicates sees the confirmed status

        if payload.decision == "confirmed" and rel.relation_type == "duplicate_of":
            canonical = db.get(CivicIssue, rel.related_issue_id)
            if canonical is not None:
                category = db.get(IssueCategory, canonical.category_id)
                if category is not None:
                    new_level, new_score, new_breakdown = (
                        priority_service.recalculate_issue_priority(
                            db, canonical, category.base_severity
                        )
                    )
                    existing_bd = copy.deepcopy(canonical.priority_breakdown or {})
                    if existing_bd.get("manual_override", {}).get("overridden"):
                        # Never silently overwrite an active supervisor manual override
                        existing_bd["original_calculated"] = new_breakdown
                        canonical.priority_breakdown = existing_bd
                    else:
                        canonical.priority_level = new_level
                        canonical.priority_score = new_score
                        canonical.priority_breakdown = new_breakdown
                        priority_recalculated = True

                    canonical_issue_id = canonical.id
                    canonical_score = float(canonical.priority_score)
                    canonical_level = canonical.priority_level

        audit_log = AuditLog(
            actor_id=current_user.user_id,
            actor_role=current_user.role_codes[0] if current_user.role_codes else None,
            action="issue.relation_reviewed",
            entity_type="issue_relations",
            entity_id=rel.id,
            region_id=issue.region_id,
            department_id=issue.current_department_id,
            summary_json={
                "source_issue_id": str(rel.source_issue_id),
                "related_issue_id": str(rel.related_issue_id),
                "relation_type": rel.relation_type,
                "previous_status": previous_status,
                "decision": payload.decision,
                "reason": payload.reason,
                "priority_recalculated": priority_recalculated,
            },
        )
        db.add(audit_log)
        db.commit()
    except AppError:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise AppError(
            code="RELATION_REVIEW_FAILED",
            message="Could not save the relation review decision.",
            status_code=500,
        ) from exc

    return GovRelationReviewOut(
        relation_id=rel.id,
        issue_id=issue.id,
        related_issue_id=rel.related_issue_id,
        relation_type=rel.relation_type,
        previous_status=previous_status,
        new_status=rel.status,
        priority_recalculated=priority_recalculated,
        canonical_issue_id=canonical_issue_id,
        canonical_priority_score=canonical_score,
        canonical_priority_level=canonical_level,
        reason=payload.reason,
    )


# ---------------------------------------------------------------------------
# Priority Override (Preserves Original Calculated Priority Safely in JSON)
# ---------------------------------------------------------------------------

def override_gov_issue_priority(
    db: Session,
    issue_id: uuid.UUID,
    payload: GovPriorityOverrideRequest,
    current_user: AuthContext,
) -> GovPriorityOverrideOut:
    _require_operational_supervisor(current_user, "override issue priority")
    scope = scope_service.resolve_gov_issue_scope(db, current_user)
    issue = scope_service.get_scoped_issue_or_404(db, issue_id, scope)

    previous_score = float(issue.priority_score)
    previous_level = issue.priority_level
    new_score = round(float(payload.priority_score), 2)
    new_level = priority_service.classify_priority_level(new_score)
    now = datetime.now(timezone.utc)
    actor_role = current_user.role_codes[0] if current_user.role_codes else None

    updated_bd = copy.deepcopy(issue.priority_breakdown or {})
    # Preserve the original calculated breakdown once — never overwrite on subsequent overrides
    if "original_calculated" not in updated_bd:
        original_snapshot = {
            k: v for k, v in updated_bd.items() if k != "manual_override"
        }
        updated_bd["original_calculated"] = original_snapshot
    original_score_raw = updated_bd["original_calculated"].get("total_score")
    original_calculated_score = (
        float(original_score_raw) if isinstance(original_score_raw, (int, float)) else previous_score
    )

    override_count = int(updated_bd.get("manual_override", {}).get("override_count", 0)) + 1
    updated_bd["manual_override"] = {
        "overridden": True,
        "override_count": override_count,
        "score": new_score,
        "level": new_level,
        "previous_score": previous_score,
        "previous_level": previous_level,
        "reason": payload.reason,
        "overridden_by": str(current_user.user_id),
        "overridden_by_role": actor_role,
        "overridden_at": now.isoformat(),
    }

    issue.priority_score = new_score
    issue.priority_level = new_level
    issue.priority_breakdown = updated_bd

    audit_log = AuditLog(
        actor_id=current_user.user_id,
        actor_role=actor_role,
        action="issue.priority_overridden",
        entity_type="civic_issues",
        entity_id=issue.id,
        region_id=issue.region_id,
        department_id=issue.current_department_id,
        summary_json={
            "previous_score": previous_score,
            "previous_level": previous_level,
            "new_score": new_score,
            "new_level": new_level,
            "original_calculated_score": original_calculated_score,
            "reason": payload.reason,
        },
    )

    try:
        db.add(audit_log)
        db.commit()
        db.refresh(issue)
    except Exception as exc:
        db.rollback()
        raise AppError(
            code="PRIORITY_OVERRIDE_FAILED",
            message="Could not save priority override.",
            status_code=500,
        ) from exc

    return GovPriorityOverrideOut(
        issue_id=issue.id,
        reference_code=issue.reference_code,
        previous_score=previous_score,
        previous_level=previous_level,
        new_score=float(issue.priority_score),
        new_level=issue.priority_level,
        original_calculated_score=original_calculated_score,
        priority_breakdown=issue.priority_breakdown or {},
        reason=payload.reason,
        updated_at=_ensure_utc(issue.updated_at),
    )


# ---------------------------------------------------------------------------
# Official Public Replies & Internal Staff Notes
# ---------------------------------------------------------------------------

def list_gov_issue_messages(
    db: Session,
    issue_id: uuid.UUID,
    current_user: AuthContext,
) -> GovMessageListOut:
    _require_operational_supervisor(current_user, "view issue messages")
    scope = scope_service.resolve_gov_issue_scope(db, current_user)
    issue = scope_service.get_scoped_issue_or_404(db, issue_id, scope)

    include_internal = scope_service.can_view_internal_notes(current_user)
    stmt = (
        select(IssueCommunication)
        .where(IssueCommunication.issue_id == issue.id)
        .order_by(IssueCommunication.created_at.asc(), IssueCommunication.id.asc())
    )
    if not include_internal:
        stmt = stmt.where(IssueCommunication.is_internal.is_(False))

    rows = db.execute(stmt).scalars().all()
    items = [
        GovMessageOut(
            id=row.id,
            issue_id=row.issue_id,
            sender_role_label=row.sender_role_label,
            message_text=row.message_text,
            is_internal=row.is_internal,
            is_own_message=(row.sender_id == current_user.user_id),
            created_at=_ensure_utc(row.created_at),
        )
        for row in rows
    ]
    return GovMessageListOut(issue_id=issue.id, items=items)


def send_gov_issue_message(
    db: Session,
    issue_id: uuid.UUID,
    payload: GovMessageCreateRequest,
    current_user: AuthContext,
) -> GovMessageOut:
    _require_operational_supervisor(current_user, "send official messages")
    if payload.is_internal and not scope_service.can_view_internal_notes(current_user):
        raise AppError(
            code="FORBIDDEN",
            message="Missing required permission to post internal staff notes.",
            status_code=403,
        )

    scope = scope_service.resolve_gov_issue_scope(db, current_user)
    issue = scope_service.get_scoped_issue_or_404(db, issue_id, scope)

    msg = IssueCommunication(
        issue_id=issue.id,
        sender_id=current_user.user_id,  # Exclusively from verified auth context
        sender_role_label=_build_staff_sender_label(current_user),
        message_text=payload.message_text,
        is_internal=payload.is_internal,
    )
    audit_log = AuditLog(
        actor_id=current_user.user_id,
        actor_role=current_user.role_codes[0] if current_user.role_codes else None,
        action="issue.staff_message_sent",
        entity_type="issue_communications",
        region_id=issue.region_id,
        department_id=issue.current_department_id,
        summary_json={
            "issue_id": str(issue.id),
            "message_length": len(payload.message_text),
            "is_internal": payload.is_internal,
        },
    )

    try:
        db.add(msg)
        db.flush()
        audit_log.entity_id = msg.id
        db.add(audit_log)
        if not payload.is_internal and issue.reporter_id != current_user.user_id:
            notification_service.create_notification(
                db,
                recipient_user_id=issue.reporter_id,
                notification_type="public_message",
                title="New official message",
                body=f"An official response was posted on report {issue.reference_code}.",
                issue_id=issue.id,
                commit=False,
            )
        db.commit()
        db.refresh(msg)
    except Exception as exc:
        db.rollback()
        raise AppError(
            code="MESSAGE_SEND_FAILED",
            message="Could not save message. Please try again.",
            status_code=500,
        ) from exc

    return GovMessageOut(
        id=msg.id,
        issue_id=msg.issue_id,
        sender_role_label=msg.sender_role_label,
        message_text=msg.message_text,
        is_internal=msg.is_internal,
        is_own_message=True,
        created_at=_ensure_utc(msg.created_at),
    )


# ---------------------------------------------------------------------------
# Scoped Government Analytics Summary
# ---------------------------------------------------------------------------

def get_gov_analytics_summary(
    db: Session,
    current_user: AuthContext,
) -> GovAnalyticsSummaryOut:
    scope = scope_service.resolve_gov_issue_scope(db, current_user)

    total_stmt = scope_service.apply_issue_scope(select(func.count(CivicIssue.id)), scope)
    total_issues = int(db.execute(total_stmt).scalar_one())

    unassigned_stmt = scope_service.apply_issue_scope(
        select(func.count(CivicIssue.id)).where(CivicIssue.current_department_id.is_(None)),
        scope,
    )
    unassigned_count = int(db.execute(unassigned_stmt).scalar_one())

    status_stmt = scope_service.apply_issue_scope(
        select(CivicIssue.status, func.count(CivicIssue.id)).group_by(CivicIssue.status),
        scope,
    )
    by_status = {row[0]: int(row[1]) for row in db.execute(status_stmt).all()}

    prio_stmt = scope_service.apply_issue_scope(
        select(CivicIssue.priority_level, func.count(CivicIssue.id)).group_by(
            CivicIssue.priority_level
        ),
        scope,
    )
    by_priority = {row[0]: int(row[1]) for row in db.execute(prio_stmt).all()}

    cat_stmt = (
        select(IssueCategory.id, IssueCategory.code, IssueCategory.name_en, func.count(CivicIssue.id))
        .join(IssueCategory, IssueCategory.id == CivicIssue.category_id)
        .group_by(IssueCategory.id, IssueCategory.code, IssueCategory.name_en)
        .order_by(func.count(CivicIssue.id).desc())
    )
    cat_stmt = scope_service.apply_issue_scope(cat_stmt, scope)
    by_category = [
        CategoryCountOut(
            category_id=r[0],
            category_code=r[1],
            category_name=r[2],
            count=int(r[3]),
        )
        for r in db.execute(cat_stmt).all()
    ]

    operator_workload: list[OperatorWorkloadOut] = []
    if not scope.is_platform_admin_only:
        wl_stmt = (
            select(
                CivicIssue.assigned_operator_id,
                UserProfile.full_name,
                CivicIssue.current_department_id,
                func.count(CivicIssue.id),
            )
            .outerjoin(UserProfile, UserProfile.user_id == CivicIssue.assigned_operator_id)
            .where(
                CivicIssue.assigned_operator_id.is_not(None),
                CivicIssue.status.in_(OPEN_WORKLOAD_STATUSES),
            )
            .group_by(
                CivicIssue.assigned_operator_id,
                UserProfile.full_name,
                CivicIssue.current_department_id,
            )
            .order_by(func.count(CivicIssue.id).desc())
        )
        wl_stmt = scope_service.apply_issue_scope(wl_stmt, scope)
        operator_workload = [
            OperatorWorkloadOut(
                operator_id=r[0],
                operator_name=r[1] or "Department Staff",
                department_id=r[2],
                open_issues_count=int(r[3]),
            )
            for r in db.execute(wl_stmt).all()
        ]

    return GovAnalyticsSummaryOut(
        total_issues=total_issues,
        unassigned_manual_triage_count=unassigned_count,
        by_status=by_status,
        by_priority=by_priority,
        by_category=by_category,
        operator_workload=operator_workload,
        is_platform_admin_redacted=scope.is_platform_admin_only,
    )
