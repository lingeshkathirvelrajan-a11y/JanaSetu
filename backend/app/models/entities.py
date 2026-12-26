"""SQLAlchemy ORM models for all 24 core JanaSetu entities + 3 join tables.

Table names, relationships, CHECK constraints, UNIQUE constraints, and indexes
align directly with `DATABASE_DESIGN.md` and `backend/database/002_schema.sql`.
Using portable SQLAlchemy types (`Uuid`, `JSON`, `Numeric`, `DateTime`) allows
running the exact same models on both Supabase PostgreSQL and local SQLite tests.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


# ---------------------------------------------------------------------------
# GROUP 1: Identity & Access Control
# ---------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_demo_account: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    profile: Mapped[Optional["UserProfile"]] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")
    role_assignments: Mapped[list["UserRole"]] = relationship(
        back_populates="user",
        foreign_keys="UserRole.user_id",
        cascade="all, delete-orphan",
    )


class Role(Base):
    __tablename__ = "roles"
    __table_args__ = (
        CheckConstraint(
            "code IN ('public_visitor','citizen','dept_operator','dept_supervisor',"
            "'district_admin','state_admin','central_admin','platform_admin')",
            name="chk_roles_code",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    name_en: Mapped[str] = mapped_column(String(100), nullable=False)
    name_ta: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    is_government_role: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    permissions: Mapped[list["RolePermission"]] = relationship(back_populates="role", cascade="all, delete-orphan")


class Permission(Base):
    __tablename__ = "permissions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    module: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class RolePermission(Base):
    """Supporting join table linking roles to permissions."""

    __tablename__ = "role_permissions"

    role_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    permission_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True)

    role: Mapped["Role"] = relationship(back_populates="permissions")
    permission: Mapped["Permission"] = relationship()


# ---------------------------------------------------------------------------
# GROUP 2: Administrative Hierarchy & Routing
# ---------------------------------------------------------------------------

class GovernmentLevel(Base):
    __tablename__ = "government_levels"
    __table_args__ = (
        CheckConstraint(
            "code IN ('central','state','district','municipal_corporation',"
            "'municipality','town_panchayat','village_panchayat','specialised_agency')",
            name="chk_gov_level_code",
        ),
        CheckConstraint("tier_order BETWEEN 1 AND 10", name="chk_gov_level_tier"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    name_en: Mapped[str] = mapped_column(String(100), nullable=False)
    name_ta: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    tier_order: Mapped[int] = mapped_column(SmallInteger, nullable=False)


class AdministrativeRegion(Base):
    __tablename__ = "administrative_regions"
    __table_args__ = (
        CheckConstraint(
            "region_type IN ('country','state','district','zone','ward','town','village')",
            name="chk_region_type",
        ),
        CheckConstraint("center_lat IS NULL OR center_lat BETWEEN -90 AND 90", name="chk_region_lat"),
        CheckConstraint("center_lng IS NULL OR center_lng BETWEEN -180 AND 180", name="chk_region_lng"),
        Index("idx_regions_parent", "parent_region_id"),
        Index("idx_regions_type", "region_type"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    parent_region_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("administrative_regions.id", ondelete="RESTRICT"), nullable=True
    )
    region_type: Mapped[str] = mapped_column(String(30), nullable=False)
    code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    name_en: Mapped[str] = mapped_column(String(150), nullable=False)
    name_ta: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    center_lat: Mapped[Optional[float]] = mapped_column(Numeric(9, 6), nullable=True)
    center_lng: Mapped[Optional[float]] = mapped_column(Numeric(9, 6), nullable=True)
    is_pilot_region: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


class UserProfile(Base):
    __tablename__ = "user_profiles"
    __table_args__ = (
        CheckConstraint("preferred_language IN ('en','ta')", name="chk_profile_lang"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    preferred_language: Mapped[str] = mapped_column(String(10), nullable=False, default="en")
    home_region_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("administrative_regions.id", ondelete="SET NULL"), nullable=True
    )
    avatar_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_verified_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    user: Mapped["User"] = relationship(back_populates="profile")


class LocalBody(Base):
    __tablename__ = "local_bodies"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    government_level_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("government_levels.id", ondelete="RESTRICT"), nullable=False
    )
    region_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("administrative_regions.id", ondelete="RESTRICT"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    name_ta: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


class Department(Base):
    __tablename__ = "departments"
    __table_args__ = (
        CheckConstraint("sla_target_hours > 0", name="chk_dept_sla"),
        Index("idx_departments_region_level", "region_id", "government_level_id"),
        Index("idx_departments_local_body", "local_body_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    local_body_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("local_bodies.id", ondelete="SET NULL"), nullable=True
    )
    government_level_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("government_levels.id", ondelete="RESTRICT"), nullable=False
    )
    region_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("administrative_regions.id", ondelete="RESTRICT"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    name_ta: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    contact_label: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    sla_target_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=72)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    government_level: Mapped["GovernmentLevel"] = relationship()
    region: Mapped["AdministrativeRegion"] = relationship()


class UserRole(Base):
    """Supporting join table assigning scoped roles to users."""

    __tablename__ = "user_roles"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("roles.id", ondelete="RESTRICT"), nullable=False)
    region_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("administrative_regions.id", ondelete="SET NULL"), nullable=True
    )
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("departments.id", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    granted_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    user: Mapped["User"] = relationship(back_populates="role_assignments", foreign_keys=[user_id])
    role: Mapped["Role"] = relationship()
    region: Mapped[Optional["AdministrativeRegion"]] = relationship()
    department: Mapped[Optional["Department"]] = relationship()


class IssueCategory(Base):
    __tablename__ = "issue_categories"
    __table_args__ = (
        CheckConstraint(
            "code IN ('roads_potholes','drainage_sewage','water_supply','streetlights',"
            "'waste_management','public_facilities','blocked_roads','civic_disruptions')",
            name="chk_category_code",
        ),
        CheckConstraint("base_severity BETWEEN 1 AND 4", name="chk_category_severity"),
        CheckConstraint("default_sla_hours > 0", name="chk_category_sla"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    name_ta: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    description_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    base_severity: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=2)
    default_sla_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=72)
    icon_key: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class DepartmentJurisdiction(Base):
    __tablename__ = "department_jurisdictions"
    __table_args__ = (
        Index("idx_jurisdictions_lookup", "category_id", "region_id", "is_active", "match_priority"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    department_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("departments.id", ondelete="CASCADE"), nullable=False)
    category_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("issue_categories.id", ondelete="RESTRICT"), nullable=False)
    region_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("administrative_regions.id", ondelete="RESTRICT"), nullable=False)
    local_body_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("local_bodies.id", ondelete="SET NULL"), nullable=True)
    asset_class: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    match_priority: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=100)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


class InfrastructureAsset(Base):
    __tablename__ = "infrastructure_assets"
    __table_args__ = (
        CheckConstraint(
            "asset_type IN ('local_road','state_highway','national_highway','storm_drain',"
            "'water_pipeline','streetlight_zone','waste_point','public_facility')",
            name="chk_asset_type",
        ),
        CheckConstraint("latitude BETWEEN -90 AND 90", name="chk_asset_lat"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="chk_asset_lng"),
        CheckConstraint("condition_status IN ('good','fair','needs_attention','unknown')", name="chk_asset_condition"),
        Index("idx_assets_region_type", "region_id", "asset_type"),
        Index("idx_assets_owner_dept", "owner_department_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    asset_code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    asset_type: Mapped[str] = mapped_column(String(40), nullable=False)
    name_en: Mapped[str] = mapped_column(String(160), nullable=False)
    name_ta: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    region_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("administrative_regions.id", ondelete="RESTRICT"), nullable=False)
    owner_department_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    latitude: Mapped[float] = mapped_column(Numeric(9, 6), nullable=False)
    longitude: Mapped[float] = mapped_column(Numeric(9, 6), nullable=False)
    condition_status: Mapped[str] = mapped_column(String(20), nullable=False, default="unknown")
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


# ---------------------------------------------------------------------------
# GROUP 3: Core Civic Issue Lifecycle
# ---------------------------------------------------------------------------

class CivicIssue(Base):
    __tablename__ = "civic_issues"
    __table_args__ = (
        CheckConstraint(
            "status IN ('submitted','under_review','assigned','in_progress',"
            "'pending_verification','resolved','closed','disputed','reopened','duplicate','rejected')",
            name="chk_issue_status",
        ),
        CheckConstraint("priority_level IN ('low','medium','high','critical')", name="chk_issue_priority"),
        CheckConstraint("priority_score BETWEEN 0 AND 100", name="chk_issue_priority_score"),
        Index("idx_issues_status_priority", "status", "priority_level"),
        Index("idx_issues_dept_status", "current_department_id", "status"),
        Index("idx_issues_region_cat_date", "region_id", "category_id", "submitted_at"),
        Index("idx_issues_reporter_date", "reporter_id", "submitted_at"),
        Index("idx_issues_operator_status", "assigned_operator_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    reference_code: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    reporter_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    category_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("issue_categories.id", ondelete="RESTRICT"), nullable=False)
    asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("infrastructure_assets.id", ondelete="SET NULL"), nullable=True)
    region_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("administrative_regions.id", ondelete="RESTRICT"), nullable=False)
    local_body_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("local_bodies.id", ondelete="SET NULL"), nullable=True)
    current_department_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    assigned_operator_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    routing_rule_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("department_jurisdictions.id", ondelete="SET NULL"), nullable=True)
    asset_class_hint: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="submitted")
    priority_level: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    priority_score: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False, default=50.0)
    priority_breakdown: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    safety_hazard_flag: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    routing_explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duplicate_of_issue_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("civic_issues.id", ondelete="SET NULL"), nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


class IssueLocation(Base):
    __tablename__ = "issue_locations"
    __table_args__ = (
        CheckConstraint("latitude BETWEEN -90 AND 90", name="chk_loc_lat"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="chk_loc_lng"),
        CheckConstraint("public_lat BETWEEN -90 AND 90", name="chk_loc_pub_lat"),
        CheckConstraint("public_lng BETWEEN -180 AND 180", name="chk_loc_pub_lng"),
        CheckConstraint("location_source IN ('map_pin','browser_gps','manual')", name="chk_loc_source"),
        Index("idx_issue_locations_exact", "latitude", "longitude"),
        Index("idx_issue_locations_public", "public_lat", "public_lng"),
    )

    issue_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("civic_issues.id", ondelete="CASCADE"), primary_key=True)
    latitude: Mapped[float] = mapped_column(Numeric(9, 6), nullable=False)
    longitude: Mapped[float] = mapped_column(Numeric(9, 6), nullable=False)
    public_lat: Mapped[float] = mapped_column(Numeric(7, 3), nullable=False)
    public_lng: Mapped[float] = mapped_column(Numeric(7, 3), nullable=False)
    address_text: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    landmark_text: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    ward_label: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    location_source: Mapped[str] = mapped_column(String(30), nullable=False, default="map_pin")


class IssueAttachment(Base):
    __tablename__ = "issue_attachments"
    __table_args__ = (
        CheckConstraint("file_size_bytes > 0", name="chk_attach_size"),
        Index("idx_attachments_issue", "issue_id"),
        Index("idx_attachments_hash", "sha256_hash"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    issue_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("civic_issues.id", ondelete="CASCADE"), nullable=False)
    uploaded_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    storage_bucket: Mapped[str] = mapped_column(String(60), nullable=False)
    storage_path: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    mime_type: Mapped[str] = mapped_column(String(60), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    width_px: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    height_px: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    exif_metadata: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    quality_signals: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    is_public_permitted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class IssueAssignment(Base):
    __tablename__ = "issue_assignments"
    __table_args__ = (
        CheckConstraint("assignment_type IN ('auto_route','manual_assign','reassignment','escalation')", name="chk_assign_type"),
        Index("idx_assignments_issue_date", "issue_id", "created_at"),
        Index("idx_assignments_to_op", "to_operator_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    issue_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("civic_issues.id", ondelete="CASCADE"), nullable=False)
    from_department_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    to_department_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False)
    from_operator_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    to_operator_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    assigned_by: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    assignment_type: Mapped[str] = mapped_column(String(20), nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class IssueStatusHistory(Base):
    __tablename__ = "issue_status_history"
    __table_args__ = (
        Index("idx_status_history_issue_date", "issue_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    issue_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("civic_issues.id", ondelete="CASCADE"), nullable=False)
    from_status: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    changed_by: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    public_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    internal_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class IssueCommunication(Base):
    __tablename__ = "issue_communications"
    __table_args__ = (
        Index("idx_communications_issue_date", "issue_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    issue_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("civic_issues.id", ondelete="CASCADE"), nullable=False)
    sender_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    sender_role_label: Mapped[str] = mapped_column(String(60), nullable=False)
    message_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_internal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class IssueRelation(Base):
    """Supporting join table linking duplicate / related / recurring issues."""

    __tablename__ = "issue_relations"
    __table_args__ = (
        CheckConstraint("relation_type IN ('duplicate_of','related_to','recurring_near')", name="chk_rel_type"),
        CheckConstraint("status IN ('suggested','confirmed','dismissed')", name="chk_rel_status"),
        CheckConstraint("source_issue_id <> related_issue_id", name="chk_rel_not_self"),
        UniqueConstraint("source_issue_id", "related_issue_id", "relation_type", name="uq_issue_relation"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    source_issue_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("civic_issues.id", ondelete="CASCADE"), nullable=False)
    related_issue_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("civic_issues.id", ondelete="CASCADE"), nullable=False)
    relation_type: Mapped[str] = mapped_column(String(20), nullable=False)
    similarity_score: Mapped[Optional[float]] = mapped_column(Numeric(4, 3), nullable=True)
    distance_meters: Mapped[Optional[float]] = mapped_column(Numeric(8, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="suggested")
    reviewed_by: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


# ---------------------------------------------------------------------------
# GROUP 4: Verification, Feedback & Accountability
# ---------------------------------------------------------------------------

class ResolutionEvidence(Base):
    __tablename__ = "resolution_evidence"
    __table_args__ = (
        CheckConstraint("file_size_bytes > 0", name="chk_res_ev_size"),
        Index("idx_resolution_evidence_issue", "issue_id", "created_at"),
        Index("idx_resolution_evidence_hash", "sha256_hash"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    issue_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("civic_issues.id", ondelete="CASCADE"), nullable=False)
    submitted_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    storage_bucket: Mapped[str] = mapped_column(String(60), nullable=False)
    storage_path: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    mime_type: Mapped[str] = mapped_column(String(60), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    width_px: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    height_px: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    captured_at_declared: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    exif_metadata: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    cv_signals: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    work_summary: Mapped[str] = mapped_column(Text, nullable=False)
    is_public_permitted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class VerificationRecord(Base):
    __tablename__ = "verification_records"
    __table_args__ = (
        CheckConstraint("decision IN ('approved','needs_rework','rejected')", name="chk_ver_decision"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    issue_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("civic_issues.id", ondelete="CASCADE"), nullable=False)
    evidence_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("resolution_evidence.id", ondelete="RESTRICT"), nullable=False)
    verifier_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    decision: Mapped[str] = mapped_column(String(20), nullable=False)
    checklist_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    remarks: Mapped[str] = mapped_column(Text, nullable=False)
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class CitizenFeedback(Base):
    __tablename__ = "citizen_feedback"
    __table_args__ = (
        CheckConstraint("feedback_type IN ('reporter','community')", name="chk_fb_type"),
        CheckConstraint("rating IS NULL OR rating BETWEEN 1 AND 5", name="chk_fb_rating"),
        UniqueConstraint("issue_id", "user_id", "feedback_type", name="uq_citizen_feedback"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    issue_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("civic_issues.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    feedback_type: Mapped[str] = mapped_column(String(20), nullable=False)
    rating: Mapped[Optional[int]] = mapped_column(SmallInteger, nullable=True)
    is_satisfied: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class Dispute(Base):
    __tablename__ = "disputes"
    __table_args__ = (
        CheckConstraint(
            "reason_code IN ('not_fixed','partial_fix','wrong_location','poor_quality','unclear_evidence','other')",
            name="chk_dispute_reason",
        ),
        CheckConstraint("status IN ('open','under_review','upheld_reopened','dismissed')", name="chk_dispute_status"),
        Index("idx_disputes_status_date", "status", "created_at"),
        Index("idx_disputes_issue", "issue_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    issue_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("civic_issues.id", ondelete="CASCADE"), nullable=False)
    raised_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    reviewed_by: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    resolution_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


# ---------------------------------------------------------------------------
# GROUP 5: Notifications, Audit & Public Transparency
# ---------------------------------------------------------------------------

class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("idx_notifications_user_read", "user_id", "is_read", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    issue_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("civic_issues.id", ondelete="CASCADE"), nullable=True)
    notification_type: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class AuditLog(Base):
    """Standard relational append-only audit log (NOT blockchain)."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("idx_audit_logs_entity", "entity_type", "entity_id"),
        Index("idx_audit_logs_actor_date", "actor_id", "created_at"),
        Index("idx_audit_logs_created", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_role: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True)
    region_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("administrative_regions.id", ondelete="SET NULL"), nullable=True)
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    summary_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    request_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class PublicProject(Base):
    __tablename__ = "public_projects"
    __table_args__ = (
        CheckConstraint("status IN ('planned','in_progress','completed','on_hold')", name="chk_proj_status"),
        CheckConstraint("source_type IN ('simulated','official_public')", name="chk_proj_source_type"),
        CheckConstraint("estimated_budget_inr IS NULL OR estimated_budget_inr >= 0", name="chk_proj_budget"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    project_code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    title_en: Mapped[str] = mapped_column(String(200), nullable=False)
    title_ta: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    region_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("administrative_regions.id", ondelete="RESTRICT"), nullable=False)
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    estimated_budget_inr: Mapped[Optional[float]] = mapped_column(Numeric(14, 2), nullable=True)
    source_name: Mapped[str] = mapped_column(String(160), nullable=False)
    source_type: Mapped[str] = mapped_column(String(30), nullable=False)
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    region: Mapped["AdministrativeRegion"] = relationship()
    department: Mapped[Optional["Department"]] = relationship()
