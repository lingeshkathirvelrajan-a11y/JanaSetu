"""Pydantic response schemas for public taxonomy and transparency directory."""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class GovernmentLevelOut(BaseModel):
    id: UUID
    code: str
    name_en: str
    name_ta: Optional[str] = None
    tier_order: int


class IssueCategoryOut(BaseModel):
    id: UUID
    code: str
    name_en: str
    name_ta: Optional[str] = None
    description_en: Optional[str] = None
    base_severity: int
    default_sla_hours: int
    icon_key: Optional[str] = None


class AdministrativeRegionOut(BaseModel):
    id: UUID
    parent_region_id: Optional[UUID] = None
    region_type: str
    code: str
    name_en: str
    name_ta: Optional[str] = None
    is_pilot_region: bool
    is_simulated: bool


class DepartmentSummaryOut(BaseModel):
    id: UUID
    code: str
    name_en: str
    name_ta: Optional[str] = None
    government_level_code: str
    government_level_name: str
    region_name: str
    sla_target_hours: int
    is_simulated: bool


class PublicProjectOut(BaseModel):
    id: UUID
    project_code: str
    title_en: str
    description: str
    region_name: str
    department_name: Optional[str] = None
    status: str
    estimated_budget_inr: Optional[float] = None
    source_name: str
    source_type: str
    last_updated_at: datetime
