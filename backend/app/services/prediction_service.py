"""Module 18 — Deterministic, read-only AI Civic Prediction & Hotspot Intelligence service.

Design, Honesty & Security Guarantees:
- Pure-Python calculations over SQLAlchemy aggregates — zero heavy ML dependencies.
- Fail-closed SQL scoping via `scope_service.resolve_gov_issue_scope()`,
  `scope_service.apply_issue_scope()`, and `intelligence_service._apply_asset_scope()`
  applied BEFORE any aggregation or scoring.
- Zero citizen PII selected or emitted: never queries `reporter_id`, `description`,
  `title`, `address_text`, exact `latitude`/`longitude`, or `IssueAttachment`.
- Strict data-sufficiency gating: returns `insufficient_data` and `null` forecast
  projections when fewer than `MIN_ISSUES_FOR_FORECAST` (5) issues or fewer than
  `MIN_ACTIVE_WEEKS_FOR_FORECAST` (2) active weeks exist.
- Heuristic weights are explicitly documented below and returned with every response;
  they are transparent prototype heuristics — NOT scientifically validated ML models.
- Optional AI narrative helper strictly explains already-computed anonymized aggregate
  JSON via `llm_provider.generate_json()` with honest EN/TA fallback.
- Strictly read-only: performs zero database inserts, updates, or deletes.
"""

from __future__ import annotations

import logging
import math
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import AuthContext
from app.models.entities import (
    AdministrativeRegion,
    CivicIssue,
    Dispute,
    InfrastructureAsset,
    IssueCategory,
    IssueLocation,
    IssueStatusHistory,
)
from app.schemas.prediction import (
    METHODOLOGY_VERSION,
    AssetRiskOut,
    CategoryRiskOut,
    ConfidenceTier,
    DataSufficiencyOut,
    ForecastRangeOut,
    HotspotRiskOut,
    PredictionLanguage,
    PredictionNarrativeOut,
    PredictionOverviewOut,
    PreventivePriorityOut,
    PriorityCue,
    RiskFactorOut,
    RiskLevel,
    VolumeProjectionOut,
    WeeklyTrendBucketOut,
)
from app.services import intelligence_service, llm_provider, scope_service
from app.services.ai_safety import sanitize_untrusted_input, scrub_configured_secrets
from app.services.llm_provider import LLMProviderError

logger = logging.getLogger("janasetu.ai.civic_prediction")

# Configurable sample-sufficiency gates (documented honest defaults)
DEFAULT_WINDOW_DAYS = 56  # 8 UTC weeks
DEFAULT_FORECAST_DAYS = 30
MIN_ISSUES_FOR_FORECAST = 5
MIN_ACTIVE_WEEKS_FOR_FORECAST = 2
SEASONAL_MIN_SPAN_DAYS = 365
MAX_WEEKLY_BUCKETS = 16
MIN_WEEKLY_BUCKETS = 4
WMA_WINDOW_WEEKS = 4
SLOPE_BLEND_FACTOR = 0.35
SLOPE_CLAMP_FRACTION = 0.50

# Documented prototype heuristic weights — NOT scientifically calibrated ML weights.
# Each group sums strictly to 1.00.
HOTSPOT_RISK_WEIGHTS: dict[str, float] = {
    "observed_volume": 0.25,
    "recent_velocity": 0.20,
    "unresolved_backlog": 0.20,
    "safety_hazard": 0.15,
    "dispute_or_reopen": 0.10,
    "recurring_cluster": 0.10,
}

CATEGORY_RISK_WEIGHTS: dict[str, float] = {
    "observed_volume": 0.30,
    "recent_velocity": 0.25,
    "unresolved_backlog": 0.25,
    "safety_hazard": 0.20,
}

ASSET_WATCH_WEIGHTS: dict[str, float] = {
    "condition_status": 0.30,
    "recurring_issues": 0.30,
    "unresolved_issues": 0.25,
    "dispute_or_reopen": 0.15,
}

ASSET_CONDITION_SCORES: dict[str, float] = {
    "needs_attention": 1.0,
    "unknown": 0.45,
    "fair": 0.35,
    "good": 0.05,
}

CORRELATION_NOTICE_EN = (
    "Historical correlations and statistical heuristics do not establish causation "
    "and cannot guarantee future complaint counts."
)
CORRELATION_NOTICE_TA = (
    "வரலாற்றுத் தொடர்புகளும் புள்ளியியல் மதிப்பீடுகளும் காரணத்தை நிரூபிக்கவோ "
    "எதிர்காலப் புகார் எண்ணிக்கையை உறுதிசெய்யவோ முடியாது."
)
DISCLAIMER_EN = (
    "Advisory predictive intelligence only (civic_prediction_v1). Projections and "
    "risk scores are transparent prototype heuristics over scoped records; no "
    "complaints, priorities, or asset statuses are modified automatically."
)
DISCLAIMER_TA = (
    "வழிகாட்டுதல் கணிப்பு நுண்ணறிவு மட்டுமே (civic_prediction_v1). முன்னறிவிப்புகளும் "
    "ஆபத்து மதிப்பெண்களும் வெளிப்படையான மதிப்பீடுகள் மட்டுமே; எந்தப் புகாரும் "
    "அல்லது சொத்து நிலையும் தானாக மாற்றப்படாது."
)

GEMINI_NARRATIVE_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "key_observations": {"type": "array", "items": {"type": "string"}},
        "recommended_focus": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["summary", "key_observations", "recommended_focus"],
}


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return round(max(low, min(high, value)), 2)


def _classify_risk_level(score: float) -> RiskLevel:
    if score >= 75.0:
        return "elevated"
    if score >= 55.0:
        return "high"
    if score >= 30.0:
        return "medium"
    return "low"


def _compute_velocity_change_pct(recent: float, previous: float) -> Optional[float]:
    """Return % change safely — returns `None` when previous baseline is zero."""
    if previous <= 0.0:
        return None
    return round(((recent - previous) / previous) * 100.0, 2)


def _compute_weighted_moving_average(counts: list[int], window: int = WMA_WINDOW_WEEKS) -> float:
    """Linearly weighted moving average giving higher weight to more recent weeks."""
    if not counts:
        return 0.0
    tail = counts[-max(1, window):]
    weights = list(range(1, len(tail) + 1))
    return sum(v * w for v, w in zip(tail, weights)) / float(sum(weights))


def _compute_linear_slope(counts: list[int]) -> float:
    """Ordinary least-squares weekly slope; returns `0.0` for fewer than 2 points."""
    n = len(counts)
    if n < 2:
        return 0.0
    x_mean = (n - 1) / 2.0
    y_mean = sum(counts) / float(n)
    denom = sum((i - x_mean) ** 2 for i in range(n))
    if denom <= 0.0:
        return 0.0
    numer = sum((i - x_mean) * (counts[i] - y_mean) for i in range(n))
    return numer / denom


def _make_factor(
    key: str,
    label: str,
    raw_value: float,
    normalized_value: float,
    weight: float,
    explanation: str,
) -> RiskFactorOut:
    norm = max(0.0, min(1.0, normalized_value))
    contribution = round(norm * weight * 100.0, 2)
    return RiskFactorOut(
        factor_key=key,
        label=label,
        raw_value=round(raw_value, 4),
        normalized_value=round(norm, 4),
        weight=weight,
        contribution=contribution,
        explanation=explanation,
    )


def _build_volume_projection(
    counts: list[int],
    *,
    forecast_days: int,
    total_issues: int,
    active_weeks: int,
    span_days: float,
    min_issues: int,
    min_active_weeks: int,
) -> tuple[DataSufficiencyOut, VolumeProjectionOut]:
    half = max(1, len(counts) // 2)
    previous_slice = counts[:-half]
    recent_slice = counts[-half:]
    recent_vel = round(sum(recent_slice) / float(len(recent_slice)), 2) if recent_slice else 0.0
    prev_vel = round(sum(previous_slice) / float(len(previous_slice)), 2) if previous_slice else 0.0
    change_pct = _compute_velocity_change_pct(recent_vel, prev_vel)

    seasonal_ok = span_days >= SEASONAL_MIN_SPAN_DAYS and total_issues >= min_issues
    sufficient = total_issues >= min_issues and active_weeks >= min_active_weeks

    if not sufficient:
        missing_parts: list[str] = []
        if total_issues < min_issues:
            missing_parts.append(f"{total_issues}/{min_issues} minimum issues")
        if active_weeks < min_active_weeks:
            missing_parts.append(f"{active_weeks}/{min_active_weeks} active weeks")
        reason = (
            "Insufficient scoped historical data for statistical volume projection "
            f"({', '.join(missing_parts)}). Projections are omitted rather than fabricated."
        )
        sufficiency = DataSufficiencyOut(
            status="insufficient_data",
            total_issues=total_issues,
            active_weeks=active_weeks,
            historical_span_days=round(span_days, 1),
            min_issues_required=min_issues,
            min_active_weeks_required=min_active_weeks,
            seasonal_analysis_available=False,
            seasonal_min_days_required=SEASONAL_MIN_SPAN_DAYS,
            reason=reason,
        )
        projection = VolumeProjectionOut(
            forecast_days=forecast_days,
            weekly_velocity_recent=recent_vel,
            weekly_velocity_previous=prev_vel,
            velocity_change_pct=change_pct,
            moving_average_weekly=None,
            linear_slope_per_week=None,
            projected_next_period=None,
            confidence_tier="insufficient",
            method_note=reason,
        )
        return sufficiency, projection

    # Determine conservative confidence tier based on volume, week coverage, and span
    if total_issues >= 25 and active_weeks >= 6 and span_days >= 42.0:
        confidence: ConfidenceTier = "high"
        spread = 0.15
    elif total_issues >= 12 and active_weeks >= 4:
        confidence = "medium"
        spread = 0.25
    else:
        confidence = "low"
        spread = 0.35

    wma = _compute_weighted_moving_average(counts, WMA_WINDOW_WEEKS)
    raw_slope = _compute_linear_slope(counts)
    slope_limit = max(wma, 1.0) * SLOPE_CLAMP_FRACTION
    clamped_slope = max(-slope_limit, min(slope_limit, raw_slope))

    weekly_mid = max(0.0, wma + SLOPE_BLEND_FACTOR * clamped_slope)
    horizon_weeks = forecast_days / 7.0
    mid_total = round(weekly_mid * horizon_weeks, 2)
    low_total = round(max(0.0, mid_total * (1.0 - spread)), 2)
    high_total = round(mid_total * (1.0 + spread), 2)

    seasonal_note = (
        " Historical span supports exploratory seasonal checks."
        if seasonal_ok
        else f" Seasonal pattern analysis is unavailable (span {span_days:.0f}d < {SEASONAL_MIN_SPAN_DAYS}d)."
    )
    reason = (
        f"Data meets prototype forecasting gates ({total_issues} issues across "
        f"{active_weeks} active UTC week(s)).{seasonal_note}"
    )
    sufficiency = DataSufficiencyOut(
        status="sufficient_data",
        total_issues=total_issues,
        active_weeks=active_weeks,
        historical_span_days=round(span_days, 1),
        min_issues_required=min_issues,
        min_active_weeks_required=min_active_weeks,
        seasonal_analysis_available=seasonal_ok,
        seasonal_min_days_required=SEASONAL_MIN_SPAN_DAYS,
        reason=reason,
    )
    projection = VolumeProjectionOut(
        forecast_days=forecast_days,
        weekly_velocity_recent=recent_vel,
        weekly_velocity_previous=prev_vel,
        velocity_change_pct=change_pct,
        moving_average_weekly=round(wma, 2),
        linear_slope_per_week=round(clamped_slope, 3),
        projected_next_period=ForecastRangeOut(low=low_total, mid=mid_total, high=high_total),
        confidence_tier=confidence,
        method_note=(
            f"Advisory {WMA_WINDOW_WEEKS}-week linearly weighted moving average blended with "
            f"clamped OLS weekly slope (factor {SLOPE_BLEND_FACTOR}, ±{int(spread * 100)}% band). "
            "Not a guaranteed future count."
        ),
    )
    return sufficiency, projection


def get_prediction_overview(
    db: Session,
    current_user: AuthContext,
    *,
    window_days: int = DEFAULT_WINDOW_DAYS,
    forecast_days: int = DEFAULT_FORECAST_DAYS,
    min_issues: int = MIN_ISSUES_FOR_FORECAST,
    min_active_weeks: int = MIN_ACTIVE_WEEKS_FOR_FORECAST,
    now: Optional[datetime] = None,
) -> PredictionOverviewOut:
    """Compute scoped, read-only predictive trends, heuristic risk scores, and priorities."""
    safe_window = max(7, min(365, int(window_days)))
    safe_forecast = max(7, min(90, int(forecast_days)))
    ref_now = _ensure_utc(now) if now is not None else datetime.now(timezone.utc)
    cutoff = ref_now - timedelta(days=safe_window)

    scope = scope_service.resolve_gov_issue_scope(db, current_user)

    # Strictly aggregate-safe columns — NEVER selects reporter_id, description, title,
    # address_text, exact latitude/longitude, or attachments.
    issues_stmt = scope_service.apply_issue_scope(
        select(
            CivicIssue.id,
            CivicIssue.category_id,
            IssueCategory.code,
            IssueCategory.name_en,
            CivicIssue.region_id,
            AdministrativeRegion.code,
            AdministrativeRegion.name_en,
            CivicIssue.asset_id,
            CivicIssue.status,
            CivicIssue.safety_hazard_flag,
            CivicIssue.submitted_at,
            IssueLocation.public_lat,
            IssueLocation.public_lng,
        )
        .join(IssueCategory, IssueCategory.id == CivicIssue.category_id)
        .join(AdministrativeRegion, AdministrativeRegion.id == CivicIssue.region_id)
        .outerjoin(IssueLocation, IssueLocation.issue_id == CivicIssue.id)
        .where(CivicIssue.submitted_at >= cutoff),
        scope,
    )
    raw_rows = db.execute(issues_stmt).all()

    # Deduplicate by issue ID so joins can never inflate counts
    issue_map: dict[uuid.UUID, tuple] = {}
    for row in raw_rows:
        issue_map.setdefault(row[0], row)
    rows = list(issue_map.values())
    issue_ids = [r[0] for r in rows]

    # Fetch dispute & reopen indicators strictly for scoped issue_ids
    disputed_or_reopened_ids: set[uuid.UUID] = set()
    if issue_ids:
        disp_ids = db.execute(
            select(Dispute.issue_id).where(Dispute.issue_id.in_(issue_ids)).distinct()
        ).scalars().all()
        disputed_or_reopened_ids.update(disp_ids)

        hist_rows = db.execute(
            select(
                IssueStatusHistory.issue_id,
                IssueStatusHistory.to_status,
            )
            .where(IssueStatusHistory.issue_id.in_(issue_ids))
            .order_by(IssueStatusHistory.created_at.asc(), IssueStatusHistory.id.asc())
        ).all()
        seen_resolved: set[uuid.UUID] = set()
        for iss_id, to_st in hist_rows:
            if to_st in ("resolved", "closed"):
                seen_resolved.add(iss_id)
            elif iss_id in seen_resolved and to_st in intelligence_service.ACTIVE_AFTER_RESOLUTION_STATUSES:
                disputed_or_reopened_ids.add(iss_id)

    for r in rows:
        if r[8] in ("disputed", "reopened"):
            disputed_or_reopened_ids.add(r[0])

    # Build UTC 7-day trend buckets (oldest -> newest)
    bucket_count = max(MIN_WEEKLY_BUCKETS, min(MAX_WEEKLY_BUCKETS, math.ceil(safe_window / 7.0)))
    weekly_buckets: list[WeeklyTrendBucketOut] = []
    submitted_times = [_ensure_utc(r[10]) for r in rows]

    for i in range(bucket_count - 1, -1, -1):
        b_end = ref_now - timedelta(days=i * 7)
        b_start = b_end - timedelta(days=7)
        b_rows = [
            r
            for r in rows
            if (b_start <= _ensure_utc(r[10]) < b_end)
            or (i == 0 and b_start <= _ensure_utc(r[10]) <= b_end)
        ]
        weekly_buckets.append(
            WeeklyTrendBucketOut(
                week_label=f"{b_start.strftime('%b %d')}–{b_end.strftime('%b %d')}",
                window_start=b_start,
                window_end=b_end,
                issue_count=len(b_rows),
                open_count=sum(
                    1 for r in b_rows if r[8] in intelligence_service.UNRESOLVED_BACKLOG_STATUSES
                ),
                resolved_or_closed_count=sum(1 for r in b_rows if r[8] in ("resolved", "closed")),
                safety_hazard_count=sum(1 for r in b_rows if bool(r[9])),
            )
        )

    counts_series = [b.issue_count for b in weekly_buckets]
    active_weeks = sum(1 for c in counts_series if c > 0)
    span_days = (
        (max(submitted_times) - min(submitted_times)).total_seconds() / 86400.0
        if len(submitted_times) >= 2
        else 0.0
    )

    sufficiency, projection = _build_volume_projection(
        counts_series,
        forecast_days=safe_forecast,
        total_issues=len(rows),
        active_weeks=active_weeks,
        span_days=span_days,
        min_issues=min_issues,
        min_active_weeks=min_active_weeks,
    )

    # Half-window boundary for velocity comparisons
    mid_cutoff = ref_now - timedelta(days=safe_window / 2.0)
    half_weeks = max(1.0, (safe_window / 2.0) / 7.0)

    # Track recurring clusters (asset OR rounded ~110 m public grid cell)
    recurring_groups: dict[tuple, set[uuid.UUID]] = defaultdict(set)
    hotspot_groups: dict[tuple[uuid.UUID, str, str, str, str], list[tuple]] = defaultdict(list)
    category_groups: dict[tuple[str, str], list[tuple]] = defaultdict(list)
    asset_issue_map: dict[uuid.UUID, list[tuple]] = defaultdict(list)

    for r in rows:
        iss_id, _cat_id, cat_code, cat_name, reg_id, reg_code, reg_name, asset_id, _st, _haz, _sub, plat, plng = r
        hotspot_groups[(reg_id, reg_code, reg_name, cat_code, cat_name)].append(r)
        category_groups[(cat_code, cat_name)].append(r)
        if asset_id is not None:
            asset_issue_map[asset_id].append(r)
            recurring_groups[("asset", str(asset_id), cat_code)].add(iss_id)
        elif plat is not None and plng is not None:
            rlat = round(float(plat), 3)
            rlng = round(float(plng), 3)
            recurring_groups[("grid", f"{rlat:.3f},{rlng:.3f}", cat_code)].add(iss_id)

    recurring_issue_ids: set[uuid.UUID] = set()
    for ids in recurring_groups.values():
        if len(ids) >= intelligence_service.RECURRING_MIN_ISSUES:
            recurring_issue_ids.update(ids)

    # Hotspot heuristic scores (0–100)
    max_hotspot_vol = max((len(v) for v in hotspot_groups.values()), default=0)
    vol_norm_denom = float(max(max_hotspot_vol, 5))

    hotspot_risks: list[HotspotRiskOut] = []
    for (reg_id, reg_code, reg_name, cat_code, cat_name), g_rows in hotspot_groups.items():
        obs = len(g_rows)
        if obs == 0:
            continue
        unresolved = sum(1 for r in g_rows if r[8] in intelligence_service.UNRESOLVED_BACKLOG_STATUSES)
        safety_cnt = sum(1 for r in g_rows if bool(r[9]))
        disp_reopen = sum(1 for r in g_rows if r[0] in disputed_or_reopened_ids)
        rec_cluster_cnt = sum(1 for r in g_rows if r[0] in recurring_issue_ids)
        recent_cnt = sum(1 for r in g_rows if _ensure_utc(r[10]) >= mid_cutoff)
        prev_cnt = obs - recent_cnt

        vol_norm = min(1.0, obs / vol_norm_denom)
        vel_ratio = (recent_cnt / max(1.0, float(prev_cnt))) if obs > 0 else 0.0
        vel_norm = min(1.0, vel_ratio / 2.0) if recent_cnt > 0 else 0.0
        backlog_ratio = unresolved / float(obs)
        safety_ratio = safety_cnt / float(obs)
        disp_ratio = disp_reopen / float(obs)
        rec_norm = 1.0 if rec_cluster_cnt >= intelligence_service.RECURRING_MIN_ISSUES else 0.0

        factors = [
            _make_factor(
                "observed_volume",
                "Observed volume",
                float(obs),
                vol_norm,
                HOTSPOT_RISK_WEIGHTS["observed_volume"],
                f"{obs} issue(s) observed in this region/category (normalized against {int(vol_norm_denom)}).",
            ),
            _make_factor(
                "recent_velocity",
                "Recent velocity",
                round(recent_cnt / half_weeks, 2),
                vel_norm,
                HOTSPOT_RISK_WEIGHTS["recent_velocity"],
                f"{recent_cnt} recent-half vs {prev_cnt} prior-half submission(s).",
            ),
            _make_factor(
                "unresolved_backlog",
                "Unresolved backlog ratio",
                backlog_ratio,
                backlog_ratio,
                HOTSPOT_RISK_WEIGHTS["unresolved_backlog"],
                f"{unresolved}/{obs} issue(s) remain unresolved.",
            ),
            _make_factor(
                "safety_hazard",
                "Safety-hazard ratio",
                safety_ratio,
                safety_ratio,
                HOTSPOT_RISK_WEIGHTS["safety_hazard"],
                f"{safety_cnt}/{obs} issue(s) flagged as non-emergency safety hazards.",
            ),
            _make_factor(
                "dispute_or_reopen",
                "Dispute / reopen ratio",
                disp_ratio,
                disp_ratio,
                HOTSPOT_RISK_WEIGHTS["dispute_or_reopen"],
                f"{disp_reopen}/{obs} issue(s) disputed or reopened.",
            ),
            _make_factor(
                "recurring_cluster",
                "Recurring cluster presence",
                float(rec_cluster_cnt),
                rec_norm,
                HOTSPOT_RISK_WEIGHTS["recurring_cluster"],
                (
                    f"{rec_cluster_cnt} issue(s) overlap a recurring asset or ~110 m grid cluster."
                    if rec_norm > 0
                    else "No recurring cluster threshold triggered in this group."
                ),
            ),
        ]
        score = _clamp(sum(f.contribution for f in factors))
        hotspot_risks.append(
            HotspotRiskOut(
                region_id=reg_id,
                region_code=reg_code,
                region_name=reg_name,
                category_code=cat_code,
                category_name=cat_name,
                risk_score=score,
                risk_level=_classify_risk_level(score),
                observed_issues=obs,
                unresolved_issues=unresolved,
                safety_hazard_issues=safety_cnt,
                disputed_or_reopened_issues=disp_reopen,
                recurring_cluster_count=rec_cluster_cnt,
                factors=factors,
            )
        )
    hotspot_risks.sort(key=lambda h: (-h.risk_score, -h.observed_issues, h.region_code, h.category_code))

    # Category risk indicators
    max_cat_vol = max((len(v) for v in category_groups.values()), default=0)
    cat_denom = float(max(max_cat_vol, 5))

    category_risks: list[CategoryRiskOut] = []
    for (cat_code, cat_name), c_rows in category_groups.items():
        obs = len(c_rows)
        if obs == 0:
            continue
        unresolved = sum(1 for r in c_rows if r[8] in intelligence_service.UNRESOLVED_BACKLOG_STATUSES)
        safety_cnt = sum(1 for r in c_rows if bool(r[9]))
        recent_cnt = sum(1 for r in c_rows if _ensure_utc(r[10]) >= mid_cutoff)
        prev_cnt = obs - recent_cnt
        rec_vel = round(recent_cnt / half_weeks, 2)
        prev_vel = round(prev_cnt / half_weeks, 2)

        vol_norm = min(1.0, obs / cat_denom)
        vel_norm = min(1.0, (recent_cnt / max(1.0, float(prev_cnt))) / 2.0) if recent_cnt > 0 else 0.0
        backlog_ratio = unresolved / float(obs)
        safety_ratio = safety_cnt / float(obs)

        c_factors = [
            _make_factor(
                "observed_volume",
                "Observed volume",
                float(obs),
                vol_norm,
                CATEGORY_RISK_WEIGHTS["observed_volume"],
                f"{obs} issue(s) in category (normalized against {int(cat_denom)}).",
            ),
            _make_factor(
                "recent_velocity",
                "Recent velocity",
                rec_vel,
                vel_norm,
                CATEGORY_RISK_WEIGHTS["recent_velocity"],
                f"{rec_vel:.2f}/week recent vs {prev_vel:.2f}/week prior.",
            ),
            _make_factor(
                "unresolved_backlog",
                "Unresolved backlog ratio",
                backlog_ratio,
                backlog_ratio,
                CATEGORY_RISK_WEIGHTS["unresolved_backlog"],
                f"{unresolved}/{obs} unresolved.",
            ),
            _make_factor(
                "safety_hazard",
                "Safety-hazard ratio",
                safety_ratio,
                safety_ratio,
                CATEGORY_RISK_WEIGHTS["safety_hazard"],
                f"{safety_cnt}/{obs} safety-flagged.",
            ),
        ]
        c_score = _clamp(sum(f.contribution for f in c_factors))
        category_risks.append(
            CategoryRiskOut(
                category_code=cat_code,
                category_name=cat_name,
                observed_issues=obs,
                recent_velocity_per_week=rec_vel,
                previous_velocity_per_week=prev_vel,
                velocity_change_pct=_compute_velocity_change_pct(rec_vel, prev_vel),
                unresolved_issues=unresolved,
                safety_hazard_ratio=round(safety_ratio, 4),
                risk_score=c_score,
                risk_level=_classify_risk_level(c_score),
                factors=c_factors,
            )
        )
    category_risks.sort(key=lambda c: (-c.risk_score, -c.observed_issues, c.category_code))

    # Infrastructure asset watchlist (strictly scoped, ZERO exact coordinates)
    asset_stmt = intelligence_service._apply_asset_scope(
        select(
            InfrastructureAsset.id,
            InfrastructureAsset.asset_code,
            InfrastructureAsset.asset_type,
            InfrastructureAsset.name_en,
            AdministrativeRegion.name_en,
            InfrastructureAsset.condition_status,
            InfrastructureAsset.is_simulated,
        )
        .join(AdministrativeRegion, AdministrativeRegion.id == InfrastructureAsset.region_id)
        .order_by(InfrastructureAsset.asset_code.asc()),
        scope,
    )
    asset_rows = db.execute(asset_stmt).all()

    asset_watchlist: list[AssetRiskOut] = []
    for a_id, a_code, a_type, a_name, r_name, cond_status, is_sim in asset_rows:
        a_issues = asset_issue_map.get(a_id, [])
        rec_cnt = sum(1 for r in a_issues if r[0] in recurring_issue_ids)
        unres_cnt = sum(1 for r in a_issues if r[8] in intelligence_service.UNRESOLVED_BACKLOG_STATUSES)
        disp_cnt = sum(1 for r in a_issues if r[0] in disputed_or_reopened_ids)

        cond_norm = ASSET_CONDITION_SCORES.get(cond_status, 0.45)
        rec_norm = min(1.0, rec_cnt / 4.0)
        unres_norm = min(1.0, unres_cnt / 3.0)
        disp_norm = min(1.0, disp_cnt / 2.0)

        a_factors = [
            _make_factor(
                "condition_status",
                "Recorded condition status",
                cond_norm,
                cond_norm,
                ASSET_WATCH_WEIGHTS["condition_status"],
                f"Asset condition recorded as '{cond_status}'.",
            ),
            _make_factor(
                "recurring_issues",
                "Recurring issue count",
                float(rec_cnt),
                rec_norm,
                ASSET_WATCH_WEIGHTS["recurring_issues"],
                f"{rec_cnt} issue(s) part of recurring clusters.",
            ),
            _make_factor(
                "unresolved_issues",
                "Unresolved issue count",
                float(unres_cnt),
                unres_norm,
                ASSET_WATCH_WEIGHTS["unresolved_issues"],
                f"{unres_cnt} unresolved issue(s) linked to this asset.",
            ),
            _make_factor(
                "dispute_or_reopen",
                "Disputed / reopened issues",
                float(disp_cnt),
                disp_norm,
                ASSET_WATCH_WEIGHTS["dispute_or_reopen"],
                f"{disp_cnt} disputed or reopened issue(s) linked to this asset.",
            ),
        ]
        w_score = _clamp(sum(f.contribution for f in a_factors))
        asset_watchlist.append(
            AssetRiskOut(
                asset_id=a_id,
                asset_code=a_code,
                asset_type=a_type,
                name_en=a_name,
                region_name=r_name,
                condition_status=cond_status,
                is_simulated=bool(is_sim),
                watch_score=w_score,
                risk_level=_classify_risk_level(w_score),
                recurring_issue_count=rec_cnt,
                unresolved_issue_count=unres_cnt,
                disputed_or_reopened_count=disp_cnt,
                factors=a_factors,
            )
        )
    asset_watchlist.sort(key=lambda a: (-a.watch_score, -a.recurring_issue_count, a.asset_code))

    # Ranked preventive-maintenance priorities (advisory only)
    priorities: list[PreventivePriorityOut] = []

    if sufficiency.status == "insufficient_data":
        priorities.append(
            PreventivePriorityOut(
                priority_id="prio:data_collection",
                priority_level="low",
                recommendation_category="data_collection",
                reference_label="Scoped monitoring window",
                related_risk_score=None,
                title="Gather more historical records before acting on forecasts",
                explanation=sufficiency.reason,
                supporting_indicators=[
                    f"observed_issues={sufficiency.total_issues}",
                    f"active_weeks={sufficiency.active_weeks}",
                ],
                suggested_action="Continue collecting verified civic reports and rely on observed queue triage until sample gates are met.",
            )
        )

    for h in hotspot_risks[:3]:
        if h.risk_score >= 45.0:
            plevel: PriorityCue = (
                "critical" if h.risk_score >= 75.0 else "high" if h.risk_score >= 60.0 else "medium"
            )
            priorities.append(
                PreventivePriorityOut(
                    priority_id=f"prio:hotspot:{h.region_code}:{h.category_code}",
                    priority_level=plevel,
                    recommendation_category="hotspot_monitoring",
                    reference_label=f"{h.region_name} — {h.category_name}",
                    related_risk_score=h.risk_score,
                    title=f"Prioritize review for {h.category_name} in {h.region_name}",
                    explanation=(
                        f"Heuristic hotspot risk score {h.risk_score:.1f}/100 ({h.risk_level}) "
                        f"across {h.observed_issues} issue(s) with {h.unresolved_issues} unresolved."
                    ),
                    supporting_indicators=[
                        f"observed={h.observed_issues}",
                        f"unresolved={h.unresolved_issues}",
                        f"safety_hazards={h.safety_hazard_issues}",
                        f"recurring={h.recurring_cluster_count}",
                    ],
                    suggested_action="Schedule supervisor inspection of open tickets and confirm whether root-cause repair is required.",
                )
            )

    for a in asset_watchlist[:3]:
        if a.watch_score >= 45.0 and (a.recurring_issue_count > 0 or a.condition_status == "needs_attention"):
            plevel = "high" if a.watch_score >= 65.0 else "medium"
            priorities.append(
                PreventivePriorityOut(
                    priority_id=f"prio:asset:{a.asset_code}",
                    priority_level=plevel,
                    recommendation_category="asset_preventive_maintenance",
                    reference_label=f"{a.name_en} ({a.asset_code})",
                    related_risk_score=a.watch_score,
                    title=f"Preventive inspection check for {a.asset_code}",
                    explanation=(
                        f"Asset watch score {a.watch_score:.1f}/100 (condition: {a.condition_status}, "
                        f"recurring: {a.recurring_issue_count}, unresolved: {a.unresolved_issue_count})."
                    ),
                    supporting_indicators=[
                        f"condition={a.condition_status}",
                        f"recurring={a.recurring_issue_count}",
                        f"unresolved={a.unresolved_issue_count}",
                    ],
                    suggested_action="Review asset maintenance history and evaluate preventive servicing.",
                )
            )

    severity_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    priorities.sort(key=lambda p: (severity_rank[p.priority_level], -(p.related_risk_score or 0.0), p.priority_id))

    documented_weights = {
        **{f"hotspot.{k}": v for k, v in HOTSPOT_RISK_WEIGHTS.items()},
        **{f"category.{k}": v for k, v in CATEGORY_RISK_WEIGHTS.items()},
        **{f"asset.{k}": v for k, v in ASSET_WATCH_WEIGHTS.items()},
    }

    return PredictionOverviewOut(
        window_days=safe_window,
        forecast_days=safe_forecast,
        is_advisory=True,
        read_only=True,
        methodology_version=METHODOLOGY_VERSION,
        data_sufficiency=sufficiency,
        is_platform_admin_redacted=scope.is_platform_admin_only,
        weekly_trends=weekly_buckets,
        volume_projection=projection,
        hotspot_risks=hotspot_risks,
        category_risks=category_risks,
        asset_watchlist=asset_watchlist,
        preventive_priorities=priorities,
        heuristic_weights_documented=documented_weights,
        is_simulated_data_notice=intelligence_service.SIMULATED_DATA_NOTICE,
        correlation_notice=CORRELATION_NOTICE_EN,
        disclaimer=DISCLAIMER_EN,
    )


def _build_anonymized_narrative_payload(overview: PredictionOverviewOut) -> dict[str, Any]:
    """Strip IDs, UUIDs, exact locations, and PII — keep aggregate numbers only."""
    return {
        "methodology_version": overview.methodology_version,
        "window_days": overview.window_days,
        "forecast_days": overview.forecast_days,
        "data_sufficiency_status": overview.data_sufficiency.status,
        "total_issues": overview.data_sufficiency.total_issues,
        "active_weeks": overview.data_sufficiency.active_weeks,
        "seasonal_analysis_available": overview.data_sufficiency.seasonal_analysis_available,
        "weekly_velocity_recent": overview.volume_projection.weekly_velocity_recent,
        "weekly_velocity_previous": overview.volume_projection.weekly_velocity_previous,
        "projected_next_period": (
            overview.volume_projection.projected_next_period.model_dump()
            if overview.volume_projection.projected_next_period is not None
            else None
        ),
        "confidence_tier": overview.volume_projection.confidence_tier,
        "top_hotspots": [
            {
                "region_name": sanitize_untrusted_input(h.region_name, max_chars=80),
                "category_name": sanitize_untrusted_input(h.category_name, max_chars=80),
                "risk_score": h.risk_score,
                "risk_level": h.risk_level,
                "observed_issues": h.observed_issues,
                "unresolved_issues": h.unresolved_issues,
            }
            for h in overview.hotspot_risks[:3]
        ],
        "top_categories": [
            {
                "category_name": sanitize_untrusted_input(c.category_name, max_chars=80),
                "risk_score": c.risk_score,
                "observed_issues": c.observed_issues,
                "unresolved_issues": c.unresolved_issues,
            }
            for c in overview.category_risks[:3]
        ],
    }


def _build_narrative_fallback(
    overview: PredictionOverviewOut,
    *,
    language: PredictionLanguage,
    fallback_reason: str,
) -> PredictionNarrativeOut:
    is_ta = language == "ta"
    suff = overview.data_sufficiency
    proj = overview.volume_projection

    if suff.status == "insufficient_data":
        summary = (
            f"கடந்த {overview.window_days} நாட்களில் {suff.total_issues} புகார்கள் மட்டுமே உள்ளதால் புள்ளியியல் முன்னறிவிப்பு கிடைக்கவில்லை."
            if is_ta
            else f"Insufficient data ({suff.total_issues} issue(s) across {suff.active_weeks} active week(s)) to project future complaint volume safely."
        )
        observations = [
            (
                "போதிய வரலாற்றுத் தரவு இல்லாததால் முன்னறிவிப்பு மதிப்புகள் தவிர்க்கப்பட்டன."
                if is_ta
                else "Projected volume band is intentionally omitted (null) because minimum sample thresholds are not met."
            )
        ]
        focus = [
            (
                "தரவு சேகரிப்பைத் தொடரவும் மற்றும் தற்போதைய புகார் வரிசையைக் கைமுறையாக மதிப்பாய்வு செய்யவும்."
                if is_ta
                else "Continue collecting verified civic reports and manage open queue items using observed counts."
            )
        ]
    else:
        band = proj.projected_next_period
        band_text = (
            f"{band.low:.1f}–{band.high:.1f}"
            if band is not None
            else ("கிடைக்கவில்லை" if is_ta else "unavailable")
        )
        summary = (
            f"கடந்த {overview.window_days} நாட்களில் {suff.total_issues} புகார்கள் காணப்பட்டன. அடுத்த {overview.forecast_days} நாட்களுக்கான ஆலோசனை மதிப்பீடு: {band_text} (நம்பகத்தன்மை: {proj.confidence_tier})."
            if is_ta
            else f"Observed {suff.total_issues} issue(s) over {overview.window_days} days. Advisory {overview.forecast_days}-day volume band: {band_text} (confidence: {proj.confidence_tier})."
        )
        observations = [
            (
                f"சமீபத்திய வாராந்திர வேகம்: {proj.weekly_velocity_recent:.2f} (முந்தையது: {proj.weekly_velocity_previous:.2f})."
                if is_ta
                else f"Weekly submission velocity: {proj.weekly_velocity_recent:.2f} recent vs {proj.weekly_velocity_previous:.2f} previous."
            )
        ]
        if overview.hotspot_risks:
            top = overview.hotspot_risks[0]
            observations.append(
                f"முதன்மைக் கண்காணிப்புப் பகுதி: {top.region_name} — {top.category_name} (மதிப்பெண் {top.risk_score:.1f}/100)."
                if is_ta
                else f"Highest heuristic hotspot score: {top.region_name} — {top.category_name} ({top.risk_score:.1f}/100, {top.risk_level})."
            )
        focus = [
            (
                "அதிக நிலுவையிலுள்ள புகார்களையும் தொடர் பிரச்சினைப் பகுதிகளையும் முதலில் ஆய்வு செய்யவும்."
                if is_ta
                else "Review high-scoring hotspots and unresolved recurring clusters with field supervisors."
            )
        ]

    return PredictionNarrativeOut(
        is_advisory=True,
        read_only=True,
        methodology_version=METHODOLOGY_VERSION,
        data_sufficiency=suff,
        language=language,
        summary=summary,
        key_observations=observations,
        recommended_focus=focus,
        source_mode="rule_based_fallback",
        fallback_reason=fallback_reason,
        model=None,
        is_simulated_data_notice=overview.is_simulated_data_notice,
        correlation_notice=CORRELATION_NOTICE_TA if is_ta else CORRELATION_NOTICE_EN,
        disclaimer=DISCLAIMER_TA if is_ta else DISCLAIMER_EN,
    )


def generate_prediction_narrative(
    overview: PredictionOverviewOut,
    *,
    language: PredictionLanguage = "en",
    settings: Optional[Settings] = None,
    client: Optional[httpx.Client] = None,
) -> PredictionNarrativeOut:
    """Optionally narrate pre-computed aggregate stats via Gemini with EN/TA fallback.

    AI NEVER calculates risk scores and NEVER receives PII, descriptions, UUIDs,
    or exact coordinates.
    """
    cfg = settings or get_settings()
    is_ta = language == "ta"

    if overview.data_sufficiency.status == "insufficient_data":
        return _build_narrative_fallback(
            overview, language=language, fallback_reason="INSUFFICIENT_DATA"
        )
    if not cfg.ai_enabled:
        return _build_narrative_fallback(
            overview, language=language, fallback_reason="AI_DISABLED"
        )
    if not cfg.is_ai_provider_configured:
        return _build_narrative_fallback(
            overview, language=language, fallback_reason="AI_NOT_CONFIGURED"
        )

    lang_label = "Tamil (தமிழ்)" if is_ta else "English"
    system_instruction = (
        "You explain pre-computed JanaSetu civic aggregate metrics for administrators.\n"
        f"Write `summary`, `key_observations`, and `recommended_focus` strictly in {lang_label}.\n"
        "STRICT RULES:\n"
        "1. Use ONLY the numbers given in the JSON below — never invent scores, counts, or dates.\n"
        "2. Do NOT claim causation, guaranteed future events, or verified emergencies.\n"
        "3. Do NOT mention citizen identity or private locations.\n"
        "4. Note clearly that figures are advisory heuristics over simulated/scoped records."
    )
    anon_payload = _build_anonymized_narrative_payload(overview)
    prompt = f"Summarize these anonymized aggregate civic metrics:\n{anon_payload}"

    try:
        llm_res = llm_provider.generate_json(
            prompt=prompt,
            json_schema=GEMINI_NARRATIVE_JSON_SCHEMA,
            system_instruction=system_instruction,
            settings=cfg,
            client=client,
        )
    except LLMProviderError as exc:
        logger.info("Prediction narrative falling back (reason=%s, lang=%s)", exc.code, language)
        return _build_narrative_fallback(overview, language=language, fallback_reason=exc.code)

    data = llm_res.data
    raw_summary = scrub_configured_secrets(str(data.get("summary") or "").strip(), cfg)
    raw_obs = data.get("key_observations")
    raw_focus = data.get("recommended_focus")
    if not raw_summary or not isinstance(raw_obs, list) or not isinstance(raw_focus, list):
        return _build_narrative_fallback(
            overview, language=language, fallback_reason="AI_INVALID_RESPONSE"
        )

    obs = [
        scrub_configured_secrets(str(item).strip(), cfg)[:260]
        for item in raw_obs
        if isinstance(item, str) and item.strip()
    ][:6]
    focus = [
        scrub_configured_secrets(str(item).strip(), cfg)[:260]
        for item in raw_focus
        if isinstance(item, str) and item.strip()
    ][:6]

    return PredictionNarrativeOut(
        is_advisory=True,
        read_only=True,
        methodology_version=METHODOLOGY_VERSION,
        data_sufficiency=overview.data_sufficiency,
        language=language,
        summary=raw_summary[:450],
        key_observations=obs,
        recommended_focus=focus,
        source_mode="llm",
        fallback_reason=None,
        model=llm_res.model,
        is_simulated_data_notice=overview.is_simulated_data_notice,
        correlation_notice=CORRELATION_NOTICE_TA if is_ta else CORRELATION_NOTICE_EN,
        disclaimer=DISCLAIMER_TA if is_ta else DISCLAIMER_EN,
    )
