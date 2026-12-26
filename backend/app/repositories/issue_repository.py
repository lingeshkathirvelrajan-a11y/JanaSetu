"""Database repository functions for civic issues (Day 5 backend foundation)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.entities import (
    AdministrativeRegion,
    AuditLog,
    CivicIssue,
    Department,
    DepartmentJurisdiction,
    IssueAssignment,
    IssueAttachment,
    IssueCategory,
    IssueCommunication,
    IssueLocation,
    IssueRelation,
    IssueStatusHistory,
)


def get_active_category(db: Session, category_id: uuid.UUID) -> Optional[IssueCategory]:
    return db.execute(
        select(IssueCategory).where(
            IssueCategory.id == category_id,
            IssueCategory.is_active.is_(True),
        )
    ).scalar_one_or_none()


def get_region_by_id(db: Session, region_id: uuid.UUID) -> Optional[AdministrativeRegion]:
    return db.get(AdministrativeRegion, region_id)


def find_routing_rule_for_region(
    db: Session,
    category_id: uuid.UUID,
    region_id: uuid.UUID,
    asset_class_hint: Optional[str],
) -> Optional[tuple[DepartmentJurisdiction, Department, Literal["exact_asset", "wildcard_region"]]]:
    """Find an active jurisdiction rule matching `(category, region, asset_class)`.

    Option A (strict safety):
    1. Exact match on active rule when a specific asset hint is provided.
    2. Wildcard match on active rule where `asset_class IS NULL`.
    3. Return `None` otherwise — NEVER fall back to an unrelated asset-specific
       rule ordered by `match_priority DESC`.
    """
    base_stmt = (
        select(DepartmentJurisdiction, Department)
        .join(Department, DepartmentJurisdiction.department_id == Department.id)
        .where(
            DepartmentJurisdiction.category_id == category_id,
            DepartmentJurisdiction.region_id == region_id,
            DepartmentJurisdiction.is_active.is_(True),
            Department.is_active.is_(True),
        )
        .order_by(DepartmentJurisdiction.match_priority.desc())
    )

    if asset_class_hint and asset_class_hint != "unknown":
        exact = db.execute(
            base_stmt.where(DepartmentJurisdiction.asset_class == asset_class_hint)
        ).first()
        if exact is not None:
            return exact[0], exact[1], "exact_asset"

    wildcard = db.execute(
        base_stmt.where(DepartmentJurisdiction.asset_class.is_(None))
    ).first()
    if wildcard is not None:
        return wildcard[0], wildcard[1], "wildcard_region"

    return None


def get_max_reference_sequence_for_year(db: Session, prefix: str) -> int:
    """Return the highest numeric sequence already used for `JS-CBE-YYYY-`."""
    codes = db.execute(
        select(CivicIssue.reference_code).where(CivicIssue.reference_code.like(f"{prefix}%"))
    ).scalars().all()
    max_seq = 0
    for code in codes:
        suffix = code[len(prefix):]
        if suffix.isdigit():
            max_seq = max(max_seq, int(suffix))
    return max_seq


def persist_issue_bundle(
    db: Session,
    issue: CivicIssue,
    location: IssueLocation,
    status_history: IssueStatusHistory,
    assignment: Optional[IssueAssignment],
    audit_log: AuditLog,
    relations: Optional[list[IssueRelation]] = None,
) -> None:
    """Stage all records for a new civic issue within the caller's DB transaction."""
    db.add(issue)
    db.flush()

    location.issue_id = issue.id
    status_history.issue_id = issue.id
    audit_log.entity_id = issue.id

    db.add(location)
    db.add(status_history)
    if assignment is not None:
        assignment.issue_id = issue.id
        db.add(assignment)
    if relations:
        for rel in relations:
            rel.source_issue_id = issue.id
        persist_issue_relations(db, relations)
    db.add(audit_log)


def find_duplicate_candidates(
    db: Session,
    category_id: uuid.UUID,
    min_lat: float,
    max_lat: float,
    min_lng: float,
    max_lng: float,
    since_dt: datetime,
    exclude_issue_id: Optional[uuid.UUID] = None,
    limit: int = 25,
) -> list[tuple[CivicIssue, IssueLocation, IssueCategory]]:
    """Query recent active issues in the same category and geographic bounding box.

    Excludes `rejected` and `duplicate` issues and optionally excludes `exclude_issue_id`.
    """
    safe_limit = max(1, min(limit, 25))
    stmt = (
        select(CivicIssue, IssueLocation, IssueCategory)
        .join(IssueLocation, IssueLocation.issue_id == CivicIssue.id)
        .join(IssueCategory, IssueCategory.id == CivicIssue.category_id)
        .where(
            CivicIssue.category_id == category_id,
            CivicIssue.status.notin_(("rejected", "duplicate")),
            CivicIssue.submitted_at >= since_dt,
            IssueLocation.latitude.between(min_lat, max_lat),
            IssueLocation.longitude.between(min_lng, max_lng),
        )
        .order_by(CivicIssue.submitted_at.desc())
        .limit(safe_limit)
    )
    if exclude_issue_id is not None:
        stmt = stmt.where(CivicIssue.id != exclude_issue_id)

    rows = db.execute(stmt).all()
    return [(r[0], r[1], r[2]) for r in rows]


def persist_issue_relations(
    db: Session,
    relations: list[IssueRelation],
) -> list[IssueRelation]:
    """Idempotently stage `issue_relations` rows within the caller's DB transaction.

    Skips self-relations (`source_issue_id == related_issue_id`) and skips rows that
    duplicate an existing or in-batch `(source_issue_id, related_issue_id, relation_type)`.
    """
    staged: list[IssueRelation] = []
    seen_keys: set[tuple[uuid.UUID, uuid.UUID, str]] = set()

    for rel in relations:
        if rel.source_issue_id == rel.related_issue_id:
            continue

        key = (rel.source_issue_id, rel.related_issue_id, rel.relation_type)
        if key in seen_keys:
            continue
        seen_keys.add(key)

        existing = db.execute(
            select(IssueRelation.id).where(
                IssueRelation.source_issue_id == rel.source_issue_id,
                IssueRelation.related_issue_id == rel.related_issue_id,
                IssueRelation.relation_type == rel.relation_type,
            )
        ).scalar_one_or_none()
        if existing is not None:
            continue

        db.add(rel)
        staged.append(rel)

    return staged


def count_confirmed_duplicates(
    db: Session,
    issue_id: uuid.UUID,
) -> int:
    """Count human-confirmed `duplicate_of` links pointing to `issue_id`.

    Excludes `suggested` and `dismissed` relations as well as `related_to` links.
    """
    count = db.execute(
        select(func.count(IssueRelation.id)).where(
            IssueRelation.related_issue_id == issue_id,
            IssueRelation.relation_type == "duplicate_of",
            IssueRelation.status == "confirmed",
        )
    ).scalar_one()
    return int(count)


def list_issues_for_reporter(
    db: Session,
    reporter_id: uuid.UUID,
    limit: int,
    offset: int,
) -> tuple[list[tuple[CivicIssue, IssueLocation, IssueCategory, AdministrativeRegion, Optional[Department]]], int]:
    total = (
        db.execute(
            select(func.count(CivicIssue.id)).where(CivicIssue.reporter_id == reporter_id)
        ).scalar_one()
    )

    stmt = (
        select(CivicIssue, IssueLocation, IssueCategory, AdministrativeRegion, Department)
        .join(IssueLocation, IssueLocation.issue_id == CivicIssue.id)
        .join(IssueCategory, IssueCategory.id == CivicIssue.category_id)
        .join(AdministrativeRegion, AdministrativeRegion.id == CivicIssue.region_id)
        .outerjoin(Department, Department.id == CivicIssue.current_department_id)
        .where(CivicIssue.reporter_id == reporter_id)
        .order_by(CivicIssue.submitted_at.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = [(r[0], r[1], r[2], r[3], r[4]) for r in db.execute(stmt).all()]
    return rows, int(total)


def get_issue_detail_for_reporter(
    db: Session,
    issue_id: uuid.UUID,
    reporter_id: uuid.UUID,
) -> Optional[tuple[CivicIssue, IssueLocation, IssueCategory, AdministrativeRegion, Optional[Department]]]:
    stmt = (
        select(CivicIssue, IssueLocation, IssueCategory, AdministrativeRegion, Department)
        .join(IssueLocation, IssueLocation.issue_id == CivicIssue.id)
        .join(IssueCategory, IssueCategory.id == CivicIssue.category_id)
        .join(AdministrativeRegion, AdministrativeRegion.id == CivicIssue.region_id)
        .outerjoin(Department, Department.id == CivicIssue.current_department_id)
        .where(
            CivicIssue.id == issue_id,
            CivicIssue.reporter_id == reporter_id,
        )
    )
    row = db.execute(stmt).first()
    if row is None:
        return None
    return row[0], row[1], row[2], row[3], row[4]


def get_issue_for_owner(
    db: Session,
    issue_id: uuid.UUID,
    reporter_id: uuid.UUID,
) -> Optional[CivicIssue]:
    return db.execute(
        select(CivicIssue).where(
            CivicIssue.id == issue_id,
            CivicIssue.reporter_id == reporter_id,
        )
    ).scalar_one_or_none()


def persist_attachment(
    db: Session,
    attachment: IssueAttachment,
    audit_log: AuditLog,
) -> IssueAttachment:
    db.add(attachment)
    db.flush()
    audit_log.entity_id = attachment.id
    db.add(audit_log)
    return attachment


def list_status_history_for_issue(
    db: Session,
    issue_id: uuid.UUID,
) -> list[IssueStatusHistory]:
    """Return status history entries sorted chronologically (oldest first)."""
    return list(
        db.execute(
            select(IssueStatusHistory)
            .where(IssueStatusHistory.issue_id == issue_id)
            .order_by(IssueStatusHistory.created_at.asc(), IssueStatusHistory.id.asc())
        ).scalars().all()
    )


def list_attachments_for_issue(
    db: Session,
    issue_id: uuid.UUID,
) -> list[IssueAttachment]:
    """Return attachment records for an issue sorted oldest first."""
    return list(
        db.execute(
            select(IssueAttachment)
            .where(IssueAttachment.issue_id == issue_id)
            .order_by(IssueAttachment.created_at.asc(), IssueAttachment.id.asc())
        ).scalars().all()
    )


def get_attachment_for_issue(
    db: Session,
    issue_id: uuid.UUID,
    attachment_id: uuid.UUID,
) -> Optional[IssueAttachment]:
    """Fetch a single attachment strictly scoped to its parent issue."""
    return db.execute(
        select(IssueAttachment).where(
            IssueAttachment.id == attachment_id,
            IssueAttachment.issue_id == issue_id,
        )
    ).scalar_one_or_none()


def list_public_messages_for_issue(
    db: Session,
    issue_id: uuid.UUID,
) -> list[IssueCommunication]:
    """Return only public (`is_internal = False`) messages sorted oldest first."""
    return list(
        db.execute(
            select(IssueCommunication)
            .where(
                IssueCommunication.issue_id == issue_id,
                IssueCommunication.is_internal.is_(False),
            )
            .order_by(IssueCommunication.created_at.asc(), IssueCommunication.id.asc())
        ).scalars().all()
    )


def persist_communication(
    db: Session,
    message: IssueCommunication,
    audit_log: AuditLog,
) -> IssueCommunication:
    db.add(message)
    db.flush()
    audit_log.entity_id = message.id
    db.add(audit_log)
    return message
