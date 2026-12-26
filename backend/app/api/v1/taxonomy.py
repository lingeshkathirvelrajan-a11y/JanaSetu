"""Public taxonomy and transparency directory endpoints (Day 3)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models.entities import (
    AdministrativeRegion,
    Department,
    GovernmentLevel,
    IssueCategory,
    PublicProject,
)
from app.schemas.taxonomy import (
    AdministrativeRegionOut,
    DepartmentSummaryOut,
    GovernmentLevelOut,
    IssueCategoryOut,
    PublicProjectOut,
)

router = APIRouter(tags=["Taxonomy & Public Directory"])

SIMULATED_DATA_NOTICE = "Simulated demonstration data — Coimbatore, Tamil Nadu pilot"


@router.get("/government-levels")
def list_government_levels(db: Session = Depends(get_db)) -> dict:
    rows = db.execute(
        select(GovernmentLevel).order_by(GovernmentLevel.tier_order.asc())
    ).scalars().all()
    items = [
        GovernmentLevelOut(
            id=r.id, code=r.code, name_en=r.name_en, name_ta=r.name_ta, tier_order=r.tier_order
        )
        for r in rows
    ]
    return {"items": items, "total": len(items), "data_notice": SIMULATED_DATA_NOTICE}


@router.get("/categories")
def list_categories(db: Session = Depends(get_db)) -> dict:
    rows = db.execute(
        select(IssueCategory)
        .where(IssueCategory.is_active.is_(True))
        .order_by(IssueCategory.base_severity.desc(), IssueCategory.name_en.asc())
    ).scalars().all()
    items = [
        IssueCategoryOut(
            id=r.id,
            code=r.code,
            name_en=r.name_en,
            name_ta=r.name_ta,
            description_en=r.description_en,
            base_severity=r.base_severity,
            default_sla_hours=r.default_sla_hours,
            icon_key=r.icon_key,
        )
        for r in rows
    ]
    return {"items": items, "total": len(items), "data_notice": SIMULATED_DATA_NOTICE}


@router.get("/regions")
def list_regions(db: Session = Depends(get_db)) -> dict:
    rows = db.execute(
        select(AdministrativeRegion).order_by(AdministrativeRegion.code.asc())
    ).scalars().all()
    items = [
        AdministrativeRegionOut(
            id=r.id,
            parent_region_id=r.parent_region_id,
            region_type=r.region_type,
            code=r.code,
            name_en=r.name_en,
            name_ta=r.name_ta,
            is_pilot_region=r.is_pilot_region,
            is_simulated=r.is_simulated,
        )
        for r in rows
    ]
    return {"items": items, "total": len(items), "data_notice": SIMULATED_DATA_NOTICE}


@router.get("/departments")
def list_departments(db: Session = Depends(get_db)) -> dict:
    rows = db.execute(
        select(Department)
        .where(Department.is_active.is_(True))
        .options(joinedload(Department.government_level), joinedload(Department.region))
        .order_by(Department.code.asc())
    ).scalars().all()
    items = [
        DepartmentSummaryOut(
            id=d.id,
            code=d.code,
            name_en=d.name_en,
            name_ta=d.name_ta,
            government_level_code=d.government_level.code,
            government_level_name=d.government_level.name_en,
            region_name=d.region.name_en,
            sla_target_hours=d.sla_target_hours,
            is_simulated=d.is_simulated,
        )
        for d in rows
    ]
    return {"items": items, "total": len(items), "data_notice": SIMULATED_DATA_NOTICE}


@router.get("/public/projects")
def list_public_projects(db: Session = Depends(get_db)) -> dict:
    rows = db.execute(
        select(PublicProject)
        .options(joinedload(PublicProject.region), joinedload(PublicProject.department))
        .order_by(PublicProject.project_code.asc())
    ).scalars().all()
    items = [
        PublicProjectOut(
            id=p.id,
            project_code=p.project_code,
            title_en=p.title_en,
            description=p.description,
            region_name=p.region.name_en,
            department_name=p.department.name_en if p.department else None,
            status=p.status,
            estimated_budget_inr=float(p.estimated_budget_inr) if p.estimated_budget_inr is not None else None,
            source_name=p.source_name,
            source_type=p.source_type,
            last_updated_at=p.last_updated_at,
        )
        for p in rows
    ]
    return {"items": items, "total": len(items), "data_notice": SIMULATED_DATA_NOTICE}
