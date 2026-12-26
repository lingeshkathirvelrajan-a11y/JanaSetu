"""Authenticated In-App Notification endpoints (Day 13 Task 2)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import AuthContext, get_current_user
from app.schemas.notification import (
    MarkAllReadOut,
    NotificationListOut,
    NotificationOut,
    UnreadCountOut,
)
from app.services import notification_service

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get(
    "",
    response_model=NotificationListOut,
    summary="List paginated in-app notifications for the authenticated user (newest first)",
)
def list_my_notifications(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    unread_only: bool = Query(default=False),
    current_user: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationListOut:
    return notification_service.list_notifications(
        db,
        current_user.user_id,
        limit=limit,
        offset=offset,
        unread_only=unread_only,
    )


@router.get(
    "/unread-count",
    response_model=UnreadCountOut,
    summary="Get unread notification count for the authenticated user",
)
def get_my_unread_count(
    current_user: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UnreadCountOut:
    return notification_service.get_unread_count(db, current_user.user_id)


@router.post(
    "/read-all",
    response_model=MarkAllReadOut,
    summary="Mark all unread notifications for the authenticated user as read",
)
def mark_all_read(
    current_user: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MarkAllReadOut:
    return notification_service.mark_all_notifications_read(db, current_user.user_id)


@router.post(
    "/{notification_id}/read",
    response_model=NotificationOut,
    summary="Mark a single owned notification as read (idempotent, 404 if non-owned)",
)
def mark_one_read(
    notification_id: UUID,
    current_user: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationOut:
    return notification_service.mark_notification_read(
        db,
        current_user.user_id,
        notification_id,
    )
