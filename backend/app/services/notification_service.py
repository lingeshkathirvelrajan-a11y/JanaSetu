"""In-app notification service (Day 13 Task 2).

Security & Transaction Guarantees:
- Every read/update query filters strictly by `Notification.user_id == user_id` in SQL.
- Missing or non-owned notification IDs return unified `404 NOT_FOUND` (anti-enumeration).
- `create_notification()` defaults to `commit=False` so workflow services (Day 13 Task 3)
  can enroll notifications atomically inside existing database transactions.
- Never dispatches external email, SMS, or push messages in this prototype (`FR-ACC-05`
  deferred post-Day 15).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional, Protocol

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.entities import (
    AdministrativeRegion,
    Notification,
    Role,
    User,
    UserRole,
)
from app.schemas.notification import (
    MarkAllReadOut,
    NotificationListOut,
    NotificationOut,
    UnreadCountOut,
)


class ExternalNotificationAdapter(Protocol):
    """Future adapter seam for external channels (email/SMS/push — FR-ACC-05 deferred).

    Not implemented or invoked in the prototype. Only in-app relational notifications exist.
    """

    def dispatch(
        self,
        *,
        notification_type: str,
        title: str,
        body: str,
    ) -> None: ...


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _to_out(row: Notification) -> NotificationOut:
    return NotificationOut(
        id=row.id,
        issue_id=row.issue_id,
        notification_type=row.notification_type,
        title=row.title,
        body=row.body,
        is_read=row.is_read,
        created_at=_ensure_utc(row.created_at),
    )


def create_notification(
    db: Session,
    *,
    recipient_user_id: uuid.UUID,
    notification_type: str,
    title: str,
    body: str,
    issue_id: Optional[uuid.UUID] = None,
    commit: bool = False,
) -> Notification:
    """Persist an in-app notification row (`commit=False` for atomic caller transactions).

    Callers MUST pass PII-free, secret-free `title` and `body` text.
    """
    clean_type = notification_type.strip()[:40]
    clean_title = title.strip()[:160]
    clean_body = body.strip()
    if not clean_type or not clean_title or not clean_body:
        raise AppError(
            code="INVALID_NOTIFICATION",
            message="Notification type, title, and body must be non-empty.",
            status_code=400,
        )

    notif = Notification(
        user_id=recipient_user_id,
        issue_id=issue_id,
        notification_type=clean_type,
        title=clean_title,
        body=clean_body,
        is_read=False,
    )
    db.add(notif)
    if commit:
        db.commit()
        db.refresh(notif)
    else:
        db.flush()
    return notif


def get_unread_count(db: Session, user_id: uuid.UUID) -> UnreadCountOut:
    """Return unread notification count via a single SQL COUNT query."""
    cnt = int(
        db.execute(
            select(func.count(Notification.id)).where(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
        ).scalar_one()
    )
    return UnreadCountOut(unread_count=cnt)


def list_notifications(
    db: Session,
    user_id: uuid.UUID,
    *,
    limit: int = 20,
    offset: int = 0,
    unread_only: bool = False,
) -> NotificationListOut:
    """List paginated notifications belonging strictly to `user_id` (newest first)."""
    base_filter = [Notification.user_id == user_id]
    if unread_only:
        base_filter.append(Notification.is_read.is_(False))

    total = int(
        db.execute(select(func.count(Notification.id)).where(*base_filter)).scalar_one()
    )
    unread_count = get_unread_count(db, user_id).unread_count

    rows = (
        db.execute(
            select(Notification)
            .where(*base_filter)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )

    return NotificationListOut(
        items=[_to_out(r) for r in rows],
        total=total,
        unread_count=unread_count,
        limit=limit,
        offset=offset,
    )


def mark_notification_read(
    db: Session,
    user_id: uuid.UUID,
    notification_id: uuid.UUID,
) -> NotificationOut:
    """Mark one owned notification as read (`404` if missing or owned by another user)."""
    notif = db.execute(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == user_id,
        )
    ).scalar_one_or_none()
    if notif is None:
        raise AppError(
            code="NOT_FOUND",
            message="Notification not found.",
            status_code=404,
        )

    if not notif.is_read:
        notif.is_read = True
        db.commit()
        db.refresh(notif)

    return _to_out(notif)


def _ancestor_region_ids(db: Session, region_id: uuid.UUID) -> frozenset[uuid.UUID]:
    """Return `region_id` and all ancestor regions up `parent_region_id` (cycle-safe)."""
    rows = db.execute(
        select(AdministrativeRegion.id, AdministrativeRegion.parent_region_id)
    ).all()
    parent_by_id: dict[uuid.UUID, Optional[uuid.UUID]] = {rid: pid for rid, pid in rows}
    if region_id not in parent_by_id:
        return frozenset()

    ancestors: set[uuid.UUID] = set()
    current: Optional[uuid.UUID] = region_id
    while current is not None and current not in ancestors:
        ancestors.add(current)
        current = parent_by_id.get(current)
    return frozenset(ancestors)


def resolve_scoped_reviewer_ids(
    db: Session,
    *,
    department_id: Optional[uuid.UUID],
    region_id: uuid.UUID,
    exclude_user_id: Optional[uuid.UUID] = None,
) -> list[uuid.UUID]:
    """Resolve active, strictly scoped reviewer IDs without cross-department broadcasting.

    - Department-assigned issues: active `dept_supervisor` users for that exact department
      whose `region_id` is `NULL` (department-wide) or equal to / an ancestor of `region_id`.
    - Manual-triage issues (`department_id is None`): active `district_admin`/`state_admin`
      users whose `region_id` is equal to / an ancestor of `region_id`.
    """
    ancestors = _ancestor_region_ids(db, region_id)
    if department_id is not None:
        rows = db.execute(
            select(UserRole.user_id, UserRole.region_id)
            .join(Role, Role.id == UserRole.role_id)
            .join(User, User.id == UserRole.user_id)
            .where(
                Role.code == "dept_supervisor",
                UserRole.is_active.is_(True),
                User.is_active.is_(True),
                UserRole.department_id == department_id,
            )
        ).all()
        recipient_ids = {
            uid
            for uid, assigned_region in rows
            if assigned_region is None or assigned_region in ancestors
        }
    else:
        if not ancestors:
            return []
        recipient_ids = set(
            db.execute(
                select(UserRole.user_id)
                .join(Role, Role.id == UserRole.role_id)
                .join(User, User.id == UserRole.user_id)
                .where(
                    Role.code.in_(("district_admin", "state_admin")),
                    UserRole.is_active.is_(True),
                    User.is_active.is_(True),
                    UserRole.region_id.in_(ancestors),
                )
            )
            .scalars()
            .all()
        )

    if exclude_user_id is not None:
        recipient_ids.discard(exclude_user_id)
    return sorted(recipient_ids, key=str)


def mark_all_notifications_read(
    db: Session,
    user_id: uuid.UUID,
) -> MarkAllReadOut:
    """Atomically mark all unread notifications for `user_id` as read (idempotent)."""
    result = db.execute(
        update(Notification)
        .where(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
        .values(is_read=True)
    )
    db.commit()
    updated = int(result.rowcount or 0)
    return MarkAllReadOut(updated_count=updated)
