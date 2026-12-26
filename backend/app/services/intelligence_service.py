"""Read-only, deterministic Civic Intelligence service (Day 12 Task 3).

Strict Guarantees:
- Applies SQL scope filters via `scope_service` BEFORE aggregation (fail closed).
- Uses UTC consistently and portable SQLAlchemy + Python aggregation.
- Zero AI/ML predictions, zero fabricated SLA targets, zero geographic risk scoring.
- Zero citizen PII, issue descriptions, private addresses, or exact coordinates.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import and_, false, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.security import AuthContext
from app.models.entities import (
    AdministrativeRegion,
    CivicIssue,
    Department,
    Dispute,
    InfrastructureAsset,
    IssueCategory,
    IssueLocation,
    IssueStatusHistory,
)
from app.schemas.intelligence import (
    AssetIntelligenceListOut,
    AssetIntelligenceOut,
    HotspotItemOut,
    HotspotSummaryOut,
    IntelligenceBreakdownOut,
    IntelligenceSummaryOut,
    IntelligenceTrendBucketOut,
    PreventiveRecommendationOut,
    RecurringClusterOut,
    RecurringIntelligenceOut,
)
from app.services import scope_service

SIMULATED_DATA_NOTICE = "Simulated demonstration data — Coimbatore, Tamil Nadu pilot"

RECURRING_WINDOW_DAYS = 60
RECURRING_MIN_ISSUES = 2
REGIONAL_CLUSTER_RECOMMENDATION_THRESHOLD = 3
BACKLOG_AGE_RECOMMENDATION_HOURS = 168.0  # 7 days (documented prototype heuristic)
TREND_BUCKET_DAYS = 7
TREND_BUCKET_COUNT = 4

OPEN_STATUSES = frozenset({"submitted", "under_review", "assigned", "reopened", "disputed"})
UNRESOLVED_BACKLOG_STATUSES = frozenset({
    "submitted",
    "under_review",
    "assigned",
    "in_progress",
    "pending_verification",
    "disputed",
    "reopened",
})
DISPUTE_ELIGIBLE_STATUSES = frozenset({"resolved", "closed", "disputed", "reopened"})
ACTIVE_AFTER_RESOLUTION_STATUSES = frozenset({"reopened", "assigned", "in_progress"})

METRIC_DEFINITIONS: dict[str, str] = {
    "avg_resolution_hours": (
        "Mean UTC hours from submitted_at to the first status history transition to 'resolved' "
        "(falls back to resolved_at when history is absent). null if no resolved issues exist."
    ),
    "avg_backlog_age_hours": (
        "Mean UTC hours from submitted_at to current time for unresolved issues "
        "(excluding resolved, closed, rejected, duplicate). null if backlog is empty."
    ),
    "dispute_rate": (
        "Distinct issues with >= 1 dispute divided by distinct dispute-eligible issues "
        "(resolved, closed, disputed, reopened, or having a dispute). Multiple disputes count once."
    ),
    "reopen_rate": (
        "Distinct issues with a status history transition to reopened/assigned/in_progress "
        "after reaching resolved/closed, divided by distinct issues ever resolved/closed."
    ),
}


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _apply_asset_scope(stmt, scope: scope_service.IssueScopeFilter):
    """Apply fail-closed scope directly to SQL queries over `InfrastructureAsset`."""
    if scope.is_national_unrestricted or scope.is_platform_admin_only:
        return stmt

    clauses = []
    if scope.has_unrestricted_departments and scope.allowed_region_ids is not None:
        if not scope.allowed_region_ids:
            return stmt.where(false())
        clauses.append(InfrastructureAsset.region_id.in_(scope.allowed_region_ids))
    elif scope.allowed_department_ids is not None:
        if not scope.allowed_department_ids:
            return stmt.where(false())
        dept_clause = InfrastructureAsset.owner_department_id.in_(scope.allowed_department_ids)
        if not scope.has_unrestricted_regions and scope.allowed_region_ids is not None:
            if not scope.allowed_region_ids:
                return stmt.where(false())
            clauses.append(and_(dept_clause, InfrastructureAsset.region_id.in_(scope.allowed_region_ids)))
        else:
            clauses.append(dept_clause)

    if not clauses:
        return stmt.where(false())
    return stmt.where(or_(*clauses))


def get_intelligence_summary(
    db: Session,
    current_user: AuthContext,
    *,
    now: Optional[datetime] = None,
) -> IntelligenceSummaryOut:
    """Compute scoped performance metrics, rates, trends, and breakdowns."""
    ref_now = _ensure_utc(now) if now is not None else datetime.now(timezone.utc)
    scope = scope_service.resolve_gov_issue_scope(db, current_user)

    issues_stmt = scope_service.apply_issue_scope(
        select(
            CivicIssue.id,
            CivicIssue.status,
            CivicIssue.current_department_id,
            Department.code,
            Department.name_en,
            CivicIssue.region_id,
            AdministrativeRegion.code,
            AdministrativeRegion.name_en,
            CivicIssue.submitted_at,
            CivicIssue.resolved_at,
        )
        .outerjoin(Department, Department.id == CivicIssue.current_department_id)
        .join(AdministrativeRegion, AdministrativeRegion.id == CivicIssue.region_id),
        scope,
    )
    rows = db.execute(issues_stmt).all()

    issue_ids = [r[0] for r in rows]
    status_counts: dict[str, int] = defaultdict(int)
    submitted_by_id: dict[uuid.UUID, datetime] = {}
    fallback_resolved_by_id: dict[uuid.UUID, Optional[datetime]] = {}
    dept_agg: dict[tuple[Optional[uuid.UUID], str, str], list[str]] = defaultdict(list)
    reg_agg: dict[tuple[uuid.UUID, str, str], list[str]] = defaultdict(list)

    backlog_ages: list[float] = []
    dispute_eligible_ids: set[uuid.UUID] = set()
    ever_resolved_ids: set[uuid.UUID] = set()

    for (iss_id, st, dept_id, dept_code, dept_name, reg_id, reg_code, reg_name, sub_at, res_at) in rows:
        sub_utc = _ensure_utc(sub_at)
        res_utc = _ensure_utc(res_at) if res_at is not None else None
        status_counts[st] += 1
        submitted_by_id[iss_id] = sub_utc
        fallback_resolved_by_id[iss_id] = res_utc

        if st in UNRESOLVED_BACKLOG_STATUSES:
            backlog_ages.append(max(0.0, (ref_now - sub_utc).total_seconds() / 3600.0))
        if st in DISPUTE_ELIGIBLE_STATUSES:
            dispute_eligible_ids.add(iss_id)
        if st in ("resolved", "closed"):
            ever_resolved_ids.add(iss_id)

        dept_key = (dept_id, dept_code or "unassigned", dept_name or "Manual District Triage")
        dept_agg[dept_key].append(st)
        reg_agg[(reg_id, reg_code, reg_name)].append(st)

    # Fetch disputes and status history strictly for the scoped issue_ids
    disputed_ids: set[uuid.UUID] = set()
    first_resolved_at: dict[uuid.UUID, datetime] = {}
    history_by_issue: dict[uuid.UUID, list[tuple[Optional[str], str, datetime]]] = defaultdict(list)

    if issue_ids:
        disp_rows = db.execute(
            select(Dispute.issue_id).where(Dispute.issue_id.in_(issue_ids)).distinct()
        ).scalars().all()
        disputed_ids = set(disp_rows)
        dispute_eligible_ids.update(disputed_ids)

        hist_rows = db.execute(
            select(
                IssueStatusHistory.issue_id,
                IssueStatusHistory.from_status,
                IssueStatusHistory.to_status,
                IssueStatusHistory.created_at,
            )
            .where(IssueStatusHistory.issue_id.in_(issue_ids))
            .order_by(IssueStatusHistory.created_at.asc(), IssueStatusHistory.id.asc())
        ).all()
        for iss_id, from_st, to_st, created_at in hist_rows:
            ts = _ensure_utc(created_at)
            history_by_issue[iss_id].append((from_st, to_st, ts))
            if to_st == "resolved" and iss_id not in first_resolved_at:
                first_resolved_at[iss_id] = ts
            if to_st in ("resolved", "closed"):
                ever_resolved_ids.add(iss_id)

    # Average resolution hours (first 'resolved' history timestamp, else fallback resolved_at)
    resolution_durations: list[float] = []
    for iss_id, sub_utc in submitted_by_id.items():
        resolved_ts = first_resolved_at.get(iss_id) or fallback_resolved_by_id.get(iss_id)
        if resolved_ts is not None:
            resolution_durations.append(max(0.0, (resolved_ts - sub_utc).total_seconds() / 3600.0))

    avg_resolution_hours = (
        round(sum(resolution_durations) / len(resolution_durations), 2)
        if resolution_durations
        else None
    )
    avg_backlog_age_hours = (
        round(sum(backlog_ages) / len(backlog_ages), 2) if backlog_ages else None
    )

    # Reopen rate: genuine return to active status after reaching resolved/closed
    reopened_ids: set[uuid.UUID] = set()
    for iss_id in ever_resolved_ids:
        seen_resolved_or_closed = False
        for _, to_st, _ in history_by_issue.get(iss_id, ()):
            if to_st in ("resolved", "closed"):
                seen_resolved_or_closed = True
            elif seen_resolved_or_closed and to_st in ACTIVE_AFTER_RESOLUTION_STATUSES:
                reopened_ids.add(iss_id)
                break

    dispute_rate = (
        round(len(disputed_ids) / len(dispute_eligible_ids), 4)
        if dispute_eligible_ids
        else None
    )
    reopen_rate = (
        round(len(reopened_ids) / len(ever_resolved_ids), 4)
        if ever_resolved_ids
        else None
    )

    # 4 rolling 7-day UTC trend buckets (oldest -> newest)
    trend_buckets: list[IntelligenceTrendBucketOut] = []
    for i in range(TREND_BUCKET_COUNT - 1, -1, -1):
        b_end = ref_now - timedelta(days=i * TREND_BUCKET_DAYS)
        b_start = b_end - timedelta(days=TREND_BUCKET_DAYS)
        cnt = sum(
            1
            for sub_utc in submitted_by_id.values()
            if (b_start <= sub_utc < b_end) or (i == 0 and b_start <= sub_utc <= b_end)
        )
        trend_buckets.append(
            IntelligenceTrendBucketOut(
                label=f"{b_start.strftime('%b %d')}–{b_end.strftime('%b %d')}",
                window_start=b_start,
                window_end=b_end,
                issue_count=cnt,
            )
        )

    dept_breakdown = sorted(
        [
            IntelligenceBreakdownOut(
                id=d_id,
                code=d_code,
                name=d_name,
                total_issues=len(sts),
                open_issues=sum(1 for s in sts if s in OPEN_STATUSES or s in ("in_progress", "pending_verification")),
                resolved_or_closed_issues=sum(1 for s in sts if s in ("resolved", "closed")),
            )
            for (d_id, d_code, d_name), sts in dept_agg.items()
        ],
        key=lambda x: (-x.total_issues, x.code),
    )

    region_breakdown = sorted(
        [
            IntelligenceBreakdownOut(
                id=r_id,
                code=r_code,
                name=r_name,
                total_issues=len(sts),
                open_issues=sum(1 for s in sts if s in OPEN_STATUSES or s in ("in_progress", "pending_verification")),
                resolved_or_closed_issues=sum(1 for s in sts if s in ("resolved", "closed")),
            )
            for (r_id, r_code, r_name), sts in reg_agg.items()
        ],
        key=lambda x: (-x.total_issues, x.code),
    )

    total = len(rows)
    open_count = sum(cnt for st, cnt in status_counts.items() if st in OPEN_STATUSES)
    return IntelligenceSummaryOut(
        total_issues=total,
        open_issues=open_count,
        in_progress_issues=status_counts.get("in_progress", 0),
        pending_verification_issues=status_counts.get("pending_verification", 0),
        resolved_issues=status_counts.get("resolved", 0),
        closed_issues=status_counts.get("closed", 0),
        avg_resolution_hours=avg_resolution_hours,
        avg_backlog_age_hours=avg_backlog_age_hours,
        dispute_rate=dispute_rate,
        disputed_issue_count=len(disputed_ids),
        dispute_eligible_issue_count=len(dispute_eligible_ids),
        reopen_rate=reopen_rate,
        reopened_issue_count=len(reopened_ids),
        ever_resolved_issue_count=len(ever_resolved_ids),
        trend_buckets=trend_buckets,
        department_breakdown=dept_breakdown,
        region_breakdown=region_breakdown,
        is_platform_admin_redacted=scope.is_platform_admin_only,
        metric_definitions=METRIC_DEFINITIONS,
        data_notice=SIMULATED_DATA_NOTICE,
    )


def get_recurring_issues_and_recommendations(
    db: Session,
    current_user: AuthContext,
    *,
    window_days: int = RECURRING_WINDOW_DAYS,
    min_issues: int = RECURRING_MIN_ISSUES,
    now: Optional[datetime] = None,
) -> RecurringIntelligenceOut:
    """Detect recurring clusters (asset first, else rounded public grid cell) + deterministic recommendations."""
    ref_now = _ensure_utc(now) if now is not None else datetime.now(timezone.utc)
    cutoff = ref_now - timedelta(days=window_days)
    scope = scope_service.resolve_gov_issue_scope(db, current_user)

    stmt = scope_service.apply_issue_scope(
        select(
            CivicIssue.id,
            CivicIssue.asset_id,
            InfrastructureAsset.asset_code,
            InfrastructureAsset.name_en,
            IssueCategory.code,
            IssueCategory.name_en,
            AdministrativeRegion.id,
            AdministrativeRegion.code,
            AdministrativeRegion.name_en,
            IssueLocation.public_lat,
            IssueLocation.public_lng,
            CivicIssue.status,
            CivicIssue.submitted_at,
        )
        .join(IssueCategory, IssueCategory.id == CivicIssue.category_id)
        .join(AdministrativeRegion, AdministrativeRegion.id == CivicIssue.region_id)
        .outerjoin(InfrastructureAsset, InfrastructureAsset.id == CivicIssue.asset_id)
        .outerjoin(IssueLocation, IssueLocation.issue_id == CivicIssue.id)
        .where(CivicIssue.submitted_at >= cutoff),
        scope,
    )
    rows = db.execute(stmt).all()

    # Deduplicate by issue.id so joins can never inflate counts
    unique_issues: dict[uuid.UUID, tuple] = {}
    for row in rows:
        unique_issues.setdefault(row[0], row)

    # Group strictly by asset OR rounded public grid cell (never both, never exact coords)
    groups: dict[tuple, dict] = {}
    region_cat_counts: dict[tuple[uuid.UUID, str, str, str, str], set[uuid.UUID]] = defaultdict(set)
    stale_backlog_by_region: dict[tuple[uuid.UUID, str, str], int] = defaultdict(int)

    for row in unique_issues.values():
        (
            iss_id,
            asset_id,
            asset_code,
            asset_name,
            cat_code,
            cat_name,
            reg_id,
            reg_code,
            reg_name,
            plat,
            plng,
            st,
            sub_at,
        ) = row
        sub_utc = _ensure_utc(sub_at)
        region_cat_counts[(reg_id, reg_code, reg_name, cat_code, cat_name)].add(iss_id)

        if st in UNRESOLVED_BACKLOG_STATUSES:
            age_hours = (ref_now - sub_utc).total_seconds() / 3600.0
            if age_hours >= BACKLOG_AGE_RECOMMENDATION_HOURS:
                stale_backlog_by_region[(reg_id, reg_code, reg_name)] += 1

        if asset_id is not None:
            gkey = ("asset", str(asset_id), cat_code)
            entry = groups.setdefault(
                gkey,
                {
                    "grouping_type": "asset",
                    "group_key": f"asset:{asset_code or asset_id}:{cat_code}",
                    "asset_id": asset_id,
                    "asset_label": f"{asset_name} ({asset_code})" if asset_code else asset_name,
                    "public_lat": None,
                    "public_lng": None,
                    "category_code": cat_code,
                    "category_name": cat_name,
                    "region_name": reg_name,
                    "issue_ids": set(),
                    "timestamps": [],
                },
            )
        elif plat is not None and plng is not None:
            rlat = round(float(plat), 3)
            rlng = round(float(plng), 3)
            gkey = ("public_grid_cell", f"{rlat:.3f},{rlng:.3f}", cat_code)
            entry = groups.setdefault(
                gkey,
                {
                    "grouping_type": "public_grid_cell",
                    "group_key": f"grid:{rlat:.3f},{rlng:.3f}:{cat_code}",
                    "asset_id": None,
                    "asset_label": None,
                    "public_lat": rlat,
                    "public_lng": rlng,
                    "category_code": cat_code,
                    "category_name": cat_name,
                    "region_name": reg_name,
                    "issue_ids": set(),
                    "timestamps": [],
                },
            )
        else:
            continue

        if iss_id not in entry["issue_ids"]:
            entry["issue_ids"].add(iss_id)
            entry["timestamps"].append(sub_utc)

    clusters: list[RecurringClusterOut] = []
    recommendations: list[PreventiveRecommendationOut] = []

    for entry in groups.values():
        count = len(entry["issue_ids"])
        if count < min_issues:
            continue
        earliest = min(entry["timestamps"])
        latest = max(entry["timestamps"])
        if entry["grouping_type"] == "asset":
            explanation = (
                f"Rule: >= {min_issues} distinct '{entry['category_name']}' issues linked to "
                f"the same asset within {window_days} days (observed: {count})."
            )
        else:
            explanation = (
                f"Rule: >= {min_issues} distinct '{entry['category_name']}' issues inside "
                f"rounded ~110 m grid cell ({entry['public_lat']:.3f}, {entry['public_lng']:.3f}) "
                f"within {window_days} days (observed: {count})."
            )

        clusters.append(
            RecurringClusterOut(
                grouping_type=entry["grouping_type"],
                group_key=entry["group_key"],
                asset_id=entry["asset_id"],
                asset_label=entry["asset_label"],
                public_lat=entry["public_lat"],
                public_lng=entry["public_lng"],
                category_code=entry["category_code"],
                category_name=entry["category_name"],
                region_name=entry["region_name"],
                distinct_issue_count=count,
                analysis_window_days=window_days,
                threshold=min_issues,
                earliest_submitted_at=earliest,
                latest_submitted_at=latest,
                rule_explanation=explanation,
            )
        )

        # Deterministic preventive maintenance recommendations
        if entry["grouping_type"] == "asset":
            recommendations.append(
                PreventiveRecommendationOut(
                    recommendation_id=f"rec:asset:{entry['asset_id']}:{entry['category_code']}",
                    reference_type="asset",
                    reference_id=str(entry["asset_id"]),
                    reference_label=entry["asset_label"] or str(entry["asset_id"]),
                    recommendation_type="asset_recurring_maintenance",
                    triggering_count=count,
                    threshold=float(min_issues),
                    analysis_window_days=window_days,
                    reason=(
                        f"Asset recorded {count} distinct '{entry['category_name']}' issues "
                        f"in the last {window_days} days (rule threshold: {min_issues})."
                    ),
                    suggested_action="Schedule preventive inspection and durable root-cause repair on this asset.",
                    is_rule_based=True,
                    data_notice=SIMULATED_DATA_NOTICE,
                )
            )
        else:
            grid_ref = f"{entry['public_lat']:.3f},{entry['public_lng']:.3f}"
            recommendations.append(
                PreventiveRecommendationOut(
                    recommendation_id=f"rec:grid:{grid_ref}:{entry['category_code']}",
                    reference_type="public_grid_cell",
                    reference_id=grid_ref,
                    reference_label=f"{entry['region_name'] or 'Area'} (~110 m grid {grid_ref})",
                    recommendation_type="area_recurring_inspection",
                    triggering_count=count,
                    threshold=float(min_issues),
                    analysis_window_days=window_days,
                    reason=(
                        f"Rounded grid cell recorded {count} distinct '{entry['category_name']}' "
                        f"issues in the last {window_days} days (rule threshold: {min_issues})."
                    ),
                    suggested_action="Inspect surrounding corridor for a recurring local defect or drainage issue.",
                    is_rule_based=True,
                    data_notice=SIMULATED_DATA_NOTICE,
                )
            )

    # Regional cluster threshold recommendation
    for (reg_id, reg_code, reg_name, cat_code, cat_name), ids in region_cat_counts.items():
        if len(ids) >= REGIONAL_CLUSTER_RECOMMENDATION_THRESHOLD:
            recommendations.append(
                PreventiveRecommendationOut(
                    recommendation_id=f"rec:region:{reg_code}:{cat_code}",
                    reference_type="region",
                    reference_id=str(reg_id),
                    reference_label=reg_name,
                    recommendation_type="regional_cluster_review",
                    triggering_count=len(ids),
                    threshold=float(REGIONAL_CLUSTER_RECOMMENDATION_THRESHOLD),
                    analysis_window_days=window_days,
                    reason=(
                        f"{reg_name} recorded {len(ids)} distinct '{cat_name}' issues in the last "
                        f"{window_days} days (rule threshold: {REGIONAL_CLUSTER_RECOMMENDATION_THRESHOLD})."
                    ),
                    suggested_action=f"Consider a targeted {cat_name.lower()} maintenance sweep across {reg_name}.",
                    is_rule_based=True,
                    data_notice=SIMULATED_DATA_NOTICE,
                )
            )

    # Backlog age recommendation (unresolved >= 7 days)
    for (reg_id, reg_code, reg_name), stale_count in stale_backlog_by_region.items():
        recommendations.append(
            PreventiveRecommendationOut(
                recommendation_id=f"rec:backlog:{reg_code}",
                reference_type="region",
                reference_id=str(reg_id),
                reference_label=reg_name,
                recommendation_type="backlog_age_review",
                triggering_count=stale_count,
                threshold=BACKLOG_AGE_RECOMMENDATION_HOURS,
                analysis_window_days=window_days,
                reason=(
                    f"{stale_count} unresolved issue(s) in {reg_name} have remained open for at "
                    f"least {int(BACKLOG_AGE_RECOMMENDATION_HOURS)} hours (7 days)."
                ),
                suggested_action="Review stalled assignments and unblock pending inspections or field work.",
                is_rule_based=True,
                data_notice=SIMULATED_DATA_NOTICE,
            )
        )

    clusters.sort(
        key=lambda c: (-c.distinct_issue_count, c.grouping_type, c.category_code, c.group_key)
    )
    recommendations.sort(key=lambda r: r.recommendation_id)

    return RecurringIntelligenceOut(
        analysis_window_days=window_days,
        threshold=min_issues,
        clusters=clusters,
        recommendations=recommendations,
        total_clusters=len(clusters),
        data_notice=SIMULATED_DATA_NOTICE,
    )


def get_civic_hotspots(
    db: Session,
    current_user: AuthContext,
    *,
    period_days: int = RECURRING_WINDOW_DAYS,
    now: Optional[datetime] = None,
) -> HotspotSummaryOut:
    """Aggregate observed issue concentrations by region, category, and status."""
    ref_now = _ensure_utc(now) if now is not None else datetime.now(timezone.utc)
    cutoff = ref_now - timedelta(days=period_days)
    scope = scope_service.resolve_gov_issue_scope(db, current_user)

    stmt = scope_service.apply_issue_scope(
        select(
            AdministrativeRegion.id,
            AdministrativeRegion.code,
            AdministrativeRegion.name_en,
            IssueCategory.code,
            IssueCategory.name_en,
            CivicIssue.status,
        )
        .join(AdministrativeRegion, AdministrativeRegion.id == CivicIssue.region_id)
        .join(IssueCategory, IssueCategory.id == CivicIssue.category_id)
        .where(CivicIssue.submitted_at >= cutoff),
        scope,
    )
    rows = db.execute(stmt).all()

    grouped: dict[tuple[uuid.UUID, str, str, str, str], dict[str, int]] = defaultdict(
        lambda: defaultdict(int)
    )
    for reg_id, reg_code, reg_name, cat_code, cat_name, st in rows:
        grouped[(reg_id, reg_code, reg_name, cat_code, cat_name)][st] += 1

    items = [
        HotspotItemOut(
            region_id=reg_id,
            region_code=reg_code,
            region_name=reg_name,
            category_code=cat_code,
            category_name=cat_name,
            status_counts=dict(sorted(st_map.items())),
            total_count=sum(st_map.values()),
            period_days=period_days,
        )
        for (reg_id, reg_code, reg_name, cat_code, cat_name), st_map in grouped.items()
    ]
    items.sort(key=lambda h: (-h.total_count, h.region_code, h.category_code))

    return HotspotSummaryOut(
        period_days=period_days,
        classification="observed_issue_counts",
        is_predictive_risk_score=False,
        items=items,
        total_groups=len(items),
        data_notice=SIMULATED_DATA_NOTICE,
    )


def list_asset_intelligence(
    db: Session,
    current_user: AuthContext,
    *,
    now: Optional[datetime] = None,
) -> AssetIntelligenceListOut:
    """Return scoped simulated infrastructure assets with safe public & recurring issue counts."""
    ref_now = _ensure_utc(now) if now is not None else datetime.now(timezone.utc)
    cutoff = ref_now - timedelta(days=RECURRING_WINDOW_DAYS)
    scope = scope_service.resolve_gov_issue_scope(db, current_user)

    asset_stmt = _apply_asset_scope(
        select(
            InfrastructureAsset,
            AdministrativeRegion.name_en,
            Department.name_en,
        )
        .join(AdministrativeRegion, AdministrativeRegion.id == InfrastructureAsset.region_id)
        .outerjoin(Department, Department.id == InfrastructureAsset.owner_department_id)
        .order_by(InfrastructureAsset.asset_code.asc()),
        scope,
    )
    asset_rows = db.execute(asset_stmt).all()
    asset_ids = [a.id for a, _, _ in asset_rows]

    public_counts: dict[uuid.UUID, int] = defaultdict(int)
    recurring_counts: dict[uuid.UUID, int] = defaultdict(int)

    if asset_ids:
        iss_rows = db.execute(
            scope_service.apply_issue_scope(
                select(
                    CivicIssue.id,
                    CivicIssue.asset_id,
                    CivicIssue.category_id,
                    CivicIssue.is_public,
                    CivicIssue.submitted_at,
                ).where(CivicIssue.asset_id.in_(asset_ids)),
                scope,
            )
        ).all()

        recent_by_asset_cat: dict[tuple[uuid.UUID, uuid.UUID], set[uuid.UUID]] = defaultdict(set)
        for iss_id, a_id, cat_id, is_pub, sub_at in iss_rows:
            if is_pub:
                public_counts[a_id] += 1
            if _ensure_utc(sub_at) >= cutoff:
                recent_by_asset_cat[(a_id, cat_id)].add(iss_id)

        for (a_id, _), ids in recent_by_asset_cat.items():
            if len(ids) >= RECURRING_MIN_ISSUES:
                recurring_counts[a_id] += len(ids)

    items = [
        AssetIntelligenceOut(
            id=asset.id,
            asset_code=asset.asset_code,
            asset_type=asset.asset_type,
            name_en=asset.name_en,
            name_ta=asset.name_ta,
            region_id=asset.region_id,
            region_name=reg_name,
            department_id=asset.owner_department_id,
            department_name=dept_name,
            condition_status=asset.condition_status,
            is_simulated=asset.is_simulated,
            public_issue_count=public_counts.get(asset.id, 0),
            recurring_issue_count=recurring_counts.get(asset.id, 0),
        )
        for asset, reg_name, dept_name in asset_rows
    ]

    return AssetIntelligenceListOut(
        items=items,
        total=len(items),
        analysis_window_days=RECURRING_WINDOW_DAYS,
        recurring_threshold=RECURRING_MIN_ISSUES,
        data_notice=SIMULATED_DATA_NOTICE,
    )
