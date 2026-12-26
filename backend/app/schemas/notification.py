"""Strict Pydantic response schemas for In-App Notifications (Day 13 Task 2).

Privacy Guarantee:
- Never exposes internal `user_id`, emails, phones, addresses, tokens, or signed URLs.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class NotificationOut(BaseModel):
    id: UUID
    issue_id: Optional[UUID] = None
    notification_type: str
    title: str
    body: str
    is_read: bool
    created_at: datetime


class NotificationListOut(BaseModel):
    items: list[NotificationOut]
    total: int
    unread_count: int
    limit: int
    offset: int


class UnreadCountOut(BaseModel):
    unread_count: int


class MarkAllReadOut(BaseModel):
    updated_count: int
