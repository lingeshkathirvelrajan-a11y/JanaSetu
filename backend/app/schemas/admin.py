"""Strict Pydantic response schemas for Day 12 Task 2 Admin Oversight APIs.

Privacy & Security Guarantees:
- Never exposes citizen email, phone, full_name, actor_id, raw request_id, exact
  addresses, internal notes, storage paths, signed URLs, or credentials.
- `DepartmentJurisdiction.notes` is strictly omitted from jurisdiction responses.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel


class AuditLogEntryOut(BaseModel):
    id: UUID
    actor_role: Optional[str] = None
    action: str
    entity_type: str
    entity_id: Optional[UUID] = None
    region_id: Optional[UUID] = None
    region_name: Optional[str] = None
    department_id: Optional[UUID] = None
    department_name: Optional[str] = None
    summary: dict[str, Any]
    created_at: datetime


class AuditLogListOut(BaseModel):
    items: list[AuditLogEntryOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class JurisdictionRuleOut(BaseModel):
    id: UUID
    department_id: UUID
    department_code: str
    department_name: str
    category_id: UUID
    category_code: str
    category_name: str
    region_id: UUID
    region_code: str
    region_name: str
    local_body_id: Optional[UUID] = None
    local_body_name: Optional[str] = None
    asset_class: Optional[str] = None
    match_priority: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class JurisdictionRuleListOut(BaseModel):
    items: list[JurisdictionRuleOut]
    total: int
    page: int
    page_size: int
    total_pages: int
