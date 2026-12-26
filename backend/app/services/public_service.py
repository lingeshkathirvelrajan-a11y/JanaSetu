"""Read-only, zero-PII Public Transparency aggregation service (Day 11 Task 1).

Security & Privacy Guarantees:
- Strictly queries ONLY `CivicIssue.is_public == True`.
- Never queries or returns `users`, `user_profiles`, `issue_communications`,
  `issue_attachments`, `resolution_evidence`, or exact `latitude`/`longitude`/`address_text`.
- Uses rounded `public_lat` / `public_lng` (~110 m grid) exclusively.
- Anonymises verification outcomes (latest decision string only) and community feedback
  (aggregate counts/average rating over `feedback_type == 'community'` only).
- Works portably on both PostgreSQL (Supabase) and SQLite (isolated tests).
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import AppError
from app.models.entities import (
    AdministrativeRegion,
    CitizenFeedback,
    CivicIssue,
    Department,
    IssueCategory,
    IssueLocation,
    IssueStatusHistory,
    VerificationRecord,
)
from app.schemas.public import (
    PublicCategoryStatOut,
    PublicCommunityFeedbackSummaryOut,
    PublicDepartmentActivityListOut,
    PublicDepartmentActivityOut,
    PublicIssueDetailOut,
    PublicIssueListOut,
    PublicIssueSummaryOut,
    PublicMapListOut,
    PublicMapPointOut,
    PublicStatsOut,
    PublicTimelineEntryOut,
)

SIMULATED_DATA_NOTICE = "Simulated demonstration data — Coimbatore, Tamil Nadu pilot"
OPEN_STATUSES = frozenset({"submitted", "under_review", "assigned", "reopened", "disputed"})


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _empty_feedback_summary() -> PublicCommunityFeedbackSummaryOut:
    return PublicCommunityFeedbackSummaryOut(
        total_count=0,
        average_rating=None,
        satisfied_count=0,
        dissatisfied_count=0,
    )


def _load_latest_verification_outcomes(
    db: Session,
    issue_ids: list[uuid.UUID],
) -> dict[uuid.UUID, str]:
    if not issue_ids:
        return {}
    rows = db.execute(
        select(VerificationRecord.issue_id, VerificationRecord.decision, VerificationRecord.verified_at)
        .where(VerificationRecord.issue_id.in_(issue_ids))
        .order_by(VerificationRecord.verified_at.asc(), VerificationRecord.id.asc())
    ).all()
    outcomes: dict[uuid.UUID, str] = {}
    for iss_id, decision, _ in rows:
        outcomes[iss_id] = decision
    return outcomes


def _load_community_feedback_summaries(
    db: Session,
    issue_ids: list[uuid.UUID],
) -> dict[uuid.UUID, PublicCommunityFeedbackSummaryOut]:
    if not issue_ids:
        return {}
    rows = db.execute(
        select(
            CitizenFeedback.issue_id,
            CitizenFeedback.rating,
            CitizenFeedback.is_satisfied,
        ).where(
            CitizenFeedback.issue_id.in_(issue_ids),
            CitizenFeedback.feedback_type == "community",
        )
    ).all()
    grouped: dict[uuid.UUID, list[tuple[Optional[int], Optional[bool]]]] = defaultdict(list)
    for iss_id, rating, is_satisfied in rows:
        grouped[iss_id].append((rating, is_satisfied))

    result: dict[uuid.UUID, PublicCommunityFeedbackSummaryOut] = {}
    for iss_id, entries in grouped.items():
        ratings = [r for r, _ in entries if r is not None]
        result[iss_id] = PublicCommunityFeedbackSummaryOut(
            total_count=len(entries),
            average_rating=round(sum(ratings) / len(ratings), 2) if ratings else None,
            satisfied_count=sum(1 for _, s in entries if s is True),
            dissatisfied_count=sum(1 for _, s in entries if s is False),
        )
    return result


def get_public_stats(db: Session) -> PublicStatsOut:
    """Compute live aggregate statistics across public civic issues."""
    status_rows = db.execute(
        select(CivicIssue.status, func.count(CivicIssue.id))
        .where(CivicIssue.is_public.is_(True))
        .group_by(CivicIssue.status)
    ).all()
    by_status = {str(st): int(cnt) for st, cnt in status_rows}

    prio_rows = db.execute(
        select(CivicIssue.priority_level, func.count(CivicIssue.id))
        .where(CivicIssue.is_public.is_(True))
        .group_by(CivicIssue.priority_level)
    ).all()
    by_priority = {str(pr): int(cnt) for pr, cnt in prio_rows}

    cat_rows = db.execute(
        select(IssueCategory.code, IssueCategory.name_en, func.count(CivicIssue.id))
        .join(CivicIssue, CivicIssue.category_id == IssueCategory.id)
        .where(CivicIssue.is_public.is_(True))
        .group_by(IssueCategory.code, IssueCategory.name_en)
        .order_by(func.count(CivicIssue.id).desc(), IssueCategory.name_en.asc())
    ).all()
    by_category = [
        PublicCategoryStatOut(category_code=code, category_name=name, count=int(cnt))
        for code, name, cnt in cat_rows
    ]

    total = sum(by_status.values())
    open_count = sum(cnt for st, cnt in by_status.items() if st in OPEN_STATUSES)
    return PublicStatsOut(
        total_issues=total,
        open_issues=open_count,
        in_progress_issues=by_status.get("in_progress", 0),
        pending_verification_issues=by_status.get("pending_verification", 0),
        resolved_issues=by_status.get("resolved", 0),
        closed_issues=by_status.get("closed", 0),
        by_status=by_status,
        by_priority=by_priority,
        by_category=by_category,
        data_notice=SIMULATED_DATA_NOTICE,
    )


def list_public_map_points(
    db: Session,
    *,
    category_code: Optional[str] = None,
    status_filter: Optional[str] = None,
    region_code: Optional[str] = None,
    limit: int = 200,
) -> PublicMapListOut:
    """Return rounded public map coordinates (~110 m grid) with zero PII."""
    stmt = (
        select(
            CivicIssue.id,
            CivicIssue.reference_code,
            IssueCategory.code,
            IssueCategory.name_en,
            AdministrativeRegion.code,
            AdministrativeRegion.name_en,
            Department.name_en,
            CivicIssue.status,
            CivicIssue.priority_level,
            IssueLocation.public_lat,
            IssueLocation.public_lng,
            CivicIssue.submitted_at,
            CivicIssue.resolved_at,
            CivicIssue.is_demo_data,
        )
        .join(IssueLocation, IssueLocation.issue_id == CivicIssue.id)
        .join(IssueCategory, IssueCategory.id == CivicIssue.category_id)
        .join(AdministrativeRegion, AdministrativeRegion.id == CivicIssue.region_id)
        .outerjoin(Department, Department.id == CivicIssue.current_department_id)
        .where(CivicIssue.is_public.is_(True))
    )

    if category_code:
        stmt = stmt.where(IssueCategory.code == category_code)
    if status_filter:
        stmt = stmt.where(CivicIssue.status == status_filter)
    if region_code:
        stmt = stmt.where(AdministrativeRegion.code == region_code)

    rows = db.execute(
        stmt.order_by(CivicIssue.submitted_at.desc(), CivicIssue.id.desc()).limit(limit)
    ).all()

    items = [
        PublicMapPointOut(
            id=iss_id,
            reference_code=ref_code,
            category_code=cat_code,
            category_name=cat_name,
            region_code=reg_code,
            region_name=reg_name,
            department_name=dept_name,
            status=st,
            priority_level=prio,
            public_lat=float(plat),
            public_lng=float(plng),
            submitted_at=_ensure_utc(sub_at),
            resolved_at=_ensure_utc(res_at) if res_at else None,
            is_demo_data=is_demo,
        )
        for (
            iss_id,
            ref_code,
            cat_code,
            cat_name,
            reg_code,
            reg_name,
            dept_name,
            st,
            prio,
            plat,
            plng,
            sub_at,
            res_at,
            is_demo,
        ) in rows
    ]
    return PublicMapListOut(items=items, total=len(items), data_notice=SIMULATED_DATA_NOTICE)


def list_public_issues(
    db: Session,
    *,
    category_code: Optional[str] = None,
    status_filter: Optional[str] = None,
    region_code: Optional[str] = None,
    department_code: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
) -> PublicIssueListOut:
    """List paginated public issue summaries with anonymised verification & community stats."""
    base_stmt = (
        select(
            CivicIssue,
            IssueCategory.code,
            IssueCategory.name_en,
            AdministrativeRegion.code,
            AdministrativeRegion.name_en,
            Department.code,
            Department.name_en,
            IssueLocation.public_lat,
            IssueLocation.public_lng,
        )
        .join(IssueLocation, IssueLocation.issue_id == CivicIssue.id)
        .join(IssueCategory, IssueCategory.id == CivicIssue.category_id)
        .join(AdministrativeRegion, AdministrativeRegion.id == CivicIssue.region_id)
        .outerjoin(Department, Department.id == CivicIssue.current_department_id)
        .where(CivicIssue.is_public.is_(True))
    )
    count_stmt = (
        select(func.count(CivicIssue.id))
        .join(IssueLocation, IssueLocation.issue_id == CivicIssue.id)
        .join(IssueCategory, IssueCategory.id == CivicIssue.category_id)
        .join(AdministrativeRegion, AdministrativeRegion.id == CivicIssue.region_id)
        .outerjoin(Department, Department.id == CivicIssue.current_department_id)
        .where(CivicIssue.is_public.is_(True))
    )

    if category_code:
        base_stmt = base_stmt.where(IssueCategory.code == category_code)
        count_stmt = count_stmt.where(IssueCategory.code == category_code)
    if status_filter:
        base_stmt = base_stmt.where(CivicIssue.status == status_filter)
        count_stmt = count_stmt.where(CivicIssue.status == status_filter)
    if region_code:
        base_stmt = base_stmt.where(AdministrativeRegion.code == region_code)
        count_stmt = count_stmt.where(AdministrativeRegion.code == region_code)
    if department_code:
        base_stmt = base_stmt.where(Department.code == department_code)
        count_stmt = count_stmt.where(Department.code == department_code)

    total = int(db.execute(count_stmt).scalar_one())
    rows = db.execute(
        base_stmt.order_by(CivicIssue.submitted_at.desc(), CivicIssue.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()

    issue_ids = [row[0].id for row in rows]
    ver_outcomes = _load_latest_verification_outcomes(db, issue_ids)
    fb_summaries = _load_community_feedback_summaries(db, issue_ids)

    items = [
        PublicIssueSummaryOut(
            id=iss.id,
            reference_code=iss.reference_code,
            category_code=cat_code,
            category_name=cat_name,
            region_code=reg_code,
            region_name=reg_name,
            department_code=dept_code,
            department_name=dept_name,
            status=iss.status,
            priority_level=iss.priority_level,
            safety_hazard_flag=iss.safety_hazard_flag,
            public_lat=float(plat),
            public_lng=float(plng),
            submitted_at=_ensure_utc(iss.submitted_at),
            resolved_at=_ensure_utc(iss.resolved_at) if iss.resolved_at else None,
            closed_at=_ensure_utc(iss.closed_at) if iss.closed_at else None,
            verification_outcome=ver_outcomes.get(iss.id),
            community_feedback=fb_summaries.get(iss.id, _empty_feedback_summary()),
            is_demo_data=iss.is_demo_data,
        )
        for (iss, cat_code, cat_name, reg_code, reg_name, dept_code, dept_name, plat, plng) in rows
    ]
    return PublicIssueListOut(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
        data_notice=SIMULATED_DATA_NOTICE,
    )


def get_public_issue_detail(db: Session, issue_id: uuid.UUID) -> PublicIssueDetailOut:
    """Return a single public issue summary with anonymised status dates and feedback summary."""
    row = db.execute(
        select(
            CivicIssue,
            IssueCategory.code,
            IssueCategory.name_en,
            AdministrativeRegion.code,
            AdministrativeRegion.name_en,
            Department.code,
            Department.name_en,
            IssueLocation.public_lat,
            IssueLocation.public_lng,
        )
        .join(IssueLocation, IssueLocation.issue_id == CivicIssue.id)
        .join(IssueCategory, IssueCategory.id == CivicIssue.category_id)
        .join(AdministrativeRegion, AdministrativeRegion.id == CivicIssue.region_id)
        .outerjoin(Department, Department.id == CivicIssue.current_department_id)
        .where(
            CivicIssue.id == issue_id,
            CivicIssue.is_public.is_(True),
        )
    ).one_or_none()
    if row is None:
        raise AppError(
            code="NOT_FOUND",
            message="Public civic issue not found.",
            status_code=404,
        )

    iss, cat_code, cat_name, reg_code, reg_name, dept_code, dept_name, plat, plng = row
    ver_outcomes = _load_latest_verification_outcomes(db, [iss.id])
    fb_summaries = _load_community_feedback_summaries(db, [iss.id])

    history_rows = db.execute(
        select(
            IssueStatusHistory.from_status,
            IssueStatusHistory.to_status,
            IssueStatusHistory.created_at,
        )
        .where(IssueStatusHistory.issue_id == iss.id)
        .order_by(IssueStatusHistory.created_at.asc(), IssueStatusHistory.id.asc())
    ).all()

    timeline = [
        PublicTimelineEntryOut(
            from_status=from_st,
            to_status=to_st,
            created_at=_ensure_utc(created_at),
        )
        for from_st, to_st, created_at in history_rows
    ]

    return PublicIssueDetailOut(
        id=iss.id,
        reference_code=iss.reference_code,
        category_code=cat_code,
        category_name=cat_name,
        region_code=reg_code,
        region_name=reg_name,
        department_code=dept_code,
        department_name=dept_name,
        status=iss.status,
        priority_level=iss.priority_level,
        safety_hazard_flag=iss.safety_hazard_flag,
        public_lat=float(plat),
        public_lng=float(plng),
        submitted_at=_ensure_utc(iss.submitted_at),
        resolved_at=_ensure_utc(iss.resolved_at) if iss.resolved_at else None,
        closed_at=_ensure_utc(iss.closed_at) if iss.closed_at else None,
        verification_outcome=ver_outcomes.get(iss.id),
        community_feedback=fb_summaries.get(iss.id, _empty_feedback_summary()),
        is_demo_data=iss.is_demo_data,
        public_timeline=timeline,
        data_notice=SIMULATED_DATA_NOTICE,
    )


def get_public_department_activity(db: Session) -> PublicDepartmentActivityListOut:
    """Compute department-wise public issue volume and average resolution hours."""
    departments = db.execute(
        select(Department)
        .where(Department.is_active.is_(True))
        .options(joinedload(Department.government_level), joinedload(Department.region))
        .order_by(Department.code.asc())
    ).scalars().all()

    issue_rows = db.execute(
        select(
            CivicIssue.current_department_id,
            CivicIssue.status,
            CivicIssue.submitted_at,
            CivicIssue.resolved_at,
        ).where(
            CivicIssue.is_public.is_(True),
            CivicIssue.current_department_id.is_not(None),
        )
    ).all()

    by_dept: dict[uuid.UUID, list[tuple[str, datetime, Optional[datetime]]]] = defaultdict(list)
    for dept_id, st, sub_at, res_at in issue_rows:
        if dept_id is not None:
            by_dept[dept_id].append((st, _ensure_utc(sub_at), _ensure_utc(res_at) if res_at else None))

    items: list[PublicDepartmentActivityOut] = []
    for dept in departments:
        entries = by_dept.get(dept.id, [])
        open_cnt = sum(1 for st, _, _ in entries if st in OPEN_STATUSES or st in ("in_progress", "pending_verification"))
        res_cnt = sum(1 for st, _, _ in entries if st in ("resolved", "closed"))
        durations = [
            max(0.0, (res_at - sub_at).total_seconds() / 3600.0)
            for _, sub_at, res_at in entries
            if res_at is not None
        ]
        avg_hours = round(sum(durations) / len(durations), 2) if durations else None

        items.append(
            PublicDepartmentActivityOut(
                department_code=dept.code,
                department_name=dept.name_en,
                government_level_name=dept.government_level.name_en,
                region_name=dept.region.name_en,
                total_issues=len(entries),
                open_issues=open_cnt,
                resolved_or_closed_issues=res_cnt,
                avg_resolution_hours=avg_hours,
                sla_target_hours=dept.sla_target_hours,
                is_simulated=dept.is_simulated,
            )
        )

    return PublicDepartmentActivityListOut(
        items=items,
        total=len(items),
        data_notice=SIMULATED_DATA_NOTICE,
    )
