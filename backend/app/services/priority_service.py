"""Deterministic, explainable civic issue priority scoring service (Day 6 Task 2).

Formula version `v2` (aligned with MODULE_SPECIFICATIONS.md):
    score = clamp(
        (base_severity * 15)
        + (25 if safety_hazard_flag else 0)
        + min(confirmed_linked_duplicates * 5, 15)
        + min(age_days * 0.5, 10),
        0,
        100,
    )

Security & integrity rules:
- Computed strictly server-side (clients cannot inject priority fields).
- Only human-confirmed `duplicate_of` relations pointing to the issue count;
  `suggested`, `dismissed`, and `related_to` relations contribute ZERO points.
- Negative counts and ages are safely clamped to zero.
- No manual priority override logic is implemented in this module.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.entities import CivicIssue
from app.repositories import issue_repository

FORMULA_VERSION = "v2"

SEVERITY_MULTIPLIER = 15.0
SAFETY_HAZARD_BONUS = 25.0
POINTS_PER_CONFIRMED_DUPLICATE = 5.0
MAX_DUPLICATE_POINTS = 15.0
POINTS_PER_AGE_DAY = 0.5
MAX_AGE_POINTS = 10.0

MIN_SCORE = 0.0
MAX_SCORE = 100.0


def classify_priority_level(score: float) -> str:
    """Map a numeric score (0–100) to canonical priority band."""
    clamped = max(MIN_SCORE, min(MAX_SCORE, float(score)))
    if clamped >= 80.0:
        return "critical"
    if clamped >= 60.0:
        return "high"
    if clamped >= 35.0:
        return "medium"
    return "low"


def compute_priority(
    base_severity: int,
    safety_hazard_flag: bool,
    linked_duplicate_count: int = 0,
    age_days: float = 0.0,
) -> tuple[str, float, dict]:
    """Compute transparent `v2` priority level, score (0–100), and JSON breakdown."""
    safe_severity = max(0, int(base_severity))
    safe_hazard = bool(safety_hazard_flag)
    safe_duplicates = max(0, int(linked_duplicate_count))
    safe_age_days = max(0.0, float(age_days))

    severity_points = round(safe_severity * SEVERITY_MULTIPLIER, 2)
    safety_hazard_points = SAFETY_HAZARD_BONUS if safe_hazard else 0.0
    duplicate_points = round(
        min(safe_duplicates * POINTS_PER_CONFIRMED_DUPLICATE, MAX_DUPLICATE_POINTS),
        2,
    )
    age_points = round(min(safe_age_days * POINTS_PER_AGE_DAY, MAX_AGE_POINTS), 2)

    raw_total = round(
        severity_points + safety_hazard_points + duplicate_points + age_points,
        2,
    )
    total_score = round(max(MIN_SCORE, min(MAX_SCORE, raw_total)), 2)
    level = classify_priority_level(total_score)

    breakdown = {
        "formula_version": FORMULA_VERSION,
        "base_severity": safe_severity,
        "severity_points": severity_points,
        "safety_hazard_flag": safe_hazard,
        "safety_hazard_points": safety_hazard_points,
        "linked_duplicate_count": safe_duplicates,
        "duplicate_points": duplicate_points,
        "age_days": round(safe_age_days, 2),
        "age_points": age_points,
        "raw_total": raw_total,
        "total_score": total_score,
    }
    return level, total_score, breakdown


def recalculate_issue_priority(
    db: Session,
    issue: CivicIssue,
    base_severity: int,
    *,
    now: Optional[datetime] = None,
) -> tuple[str, float, dict]:
    """Recalculate an existing issue's priority from confirmed duplicates and age.

    Uses `issue_repository.count_confirmed_duplicates(db, issue.id)`, which counts
    only `relation_type='duplicate_of'`, `status='confirmed'`, `related_issue_id=issue.id`
    (preventing double-counting under `uq_issue_relation` and ignoring suggested,
    dismissed, and `related_to` links).

    Side-effect free: returns `(level, score, breakdown)` without mutating or
    committing the database row.
    """
    ref_now = now or datetime.now(timezone.utc)
    if ref_now.tzinfo is None:
        ref_now = ref_now.replace(tzinfo=timezone.utc)

    submitted_at = issue.submitted_at
    if submitted_at.tzinfo is None:
        submitted_at = submitted_at.replace(tzinfo=timezone.utc)

    age_days = max(0.0, (ref_now - submitted_at).total_seconds() / 86400.0)
    confirmed_duplicates = issue_repository.count_confirmed_duplicates(db, issue.id)

    return compute_priority(
        base_severity=base_severity,
        safety_hazard_flag=issue.safety_hazard_flag,
        linked_duplicate_count=confirmed_duplicates,
        age_days=age_days,
    )
