"""Pure-Python intelligent duplicate and related civic issue detection (Day 6 Task 1).

Design principles:
- Zero extra ML/NLP dependencies — deterministic, transparent, and explainable.
- Reuses `bounding_box()` and `haversine_distance_meters()` from `app.utils.geo`.
- Privacy-safe output: never exposes reporter identity, contact info, exact coordinates,
  private addresses, attachments, or internal staff notes.
- Advisory only: never auto-merges, auto-rejects, deletes, or boosts priority on
  suggested matches. Only human-confirmed duplicates count toward priority later.
"""

from __future__ import annotations

import math
import re
import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.entities import IssueRelation
from app.repositories import issue_repository
from app.schemas.issue import (
    CandidateDuplicateOut,
    DuplicateCheckRequest,
    DuplicateCheckResponse,
)
from app.utils.geo import bounding_box, haversine_distance_meters

DEFAULT_RADIUS_METERS = 150.0
STRONG_PROXIMITY_METERS = 50.0
DEFAULT_WINDOW_DAYS = 30
MAX_CANDIDATES = 25

DUPLICATE_SIMILARITY_THRESHOLD = 0.45
STRONG_PROXIMITY_SIMILARITY_THRESHOLD = 0.25

_TOKEN_RE = re.compile(r"[a-z0-9]+")

_STOPWORDS = frozenset({
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "in", "on", "at", "to", "for", "of", "and", "or", "by", "with", "from",
    "near", "this", "that", "these", "those", "it", "its", "as", "has",
    "have", "had", "not", "no", "very", "also", "there", "their", "our",
    "please", "lot", "here", "into", "out", "over", "under", "about",
})


def tokenize_text(text: str) -> list[str]:
    """Normalize text into lowercase alphanumeric tokens, dropping common stopwords."""
    raw_tokens = [tok for tok in _TOKEN_RE.findall(text.lower()) if len(tok) >= 2]
    filtered = [tok for tok in raw_tokens if tok not in _STOPWORDS]
    return filtered if filtered else raw_tokens


def compute_text_similarity(text_a: str, text_b: str) -> float:
    """Compute a bounded `[0.0, 1.0]` similarity score blending Jaccard and TF cosine."""
    tokens_a = tokenize_text(text_a)
    tokens_b = tokenize_text(text_b)
    if not tokens_a or not tokens_b:
        return 0.0

    set_a = set(tokens_a)
    set_b = set(tokens_b)
    union_len = len(set_a | set_b)
    jaccard = len(set_a & set_b) / union_len if union_len else 0.0

    counts_a = Counter(tokens_a)
    counts_b = Counter(tokens_b)
    shared_terms = set(counts_a.keys()) & set(counts_b.keys())
    dot = sum(counts_a[t] * counts_b[t] for t in shared_terms)
    norm_a = math.sqrt(sum(v * v for v in counts_a.values()))
    norm_b = math.sqrt(sum(v * v for v in counts_b.values()))
    cosine = dot / (norm_a * norm_b) if (norm_a > 0.0 and norm_b > 0.0) else 0.0

    score = 0.5 * jaccard + 0.5 * cosine
    return round(max(0.0, min(1.0, score)), 3)


def classify_relation(
    distance_meters: float,
    similarity_score: float,
    radius_meters: float = DEFAULT_RADIUS_METERS,
) -> Optional[Literal["duplicate_of", "related_to"]]:
    """Classify a candidate match using proximity and text-similarity thresholds."""
    if distance_meters > radius_meters:
        return None
    if (
        distance_meters <= STRONG_PROXIMITY_METERS
        and similarity_score >= STRONG_PROXIMITY_SIMILARITY_THRESHOLD
    ):
        return "duplicate_of"
    if similarity_score >= DUPLICATE_SIMILARITY_THRESHOLD:
        return "duplicate_of"
    return "related_to"


def find_potential_duplicates(
    db: Session,
    *,
    category_id: uuid.UUID,
    latitude: float,
    longitude: float,
    title: str,
    description: str,
    exclude_issue_id: Optional[uuid.UUID] = None,
    radius_meters: float = DEFAULT_RADIUS_METERS,
    window_days: int = DEFAULT_WINDOW_DAYS,
    limit: int = MAX_CANDIDATES,
    now: Optional[datetime] = None,
) -> list[CandidateDuplicateOut]:
    """Find privacy-safe duplicate and nearby related candidates within radius & window."""
    safe_limit = max(1, min(limit, MAX_CANDIDATES))
    ref_now = now or datetime.now(timezone.utc)
    if ref_now.tzinfo is None:
        ref_now = ref_now.replace(tzinfo=timezone.utc)
    since_dt = ref_now - timedelta(days=window_days)

    min_lat, max_lat, min_lng, max_lng = bounding_box(latitude, longitude, radius_meters)
    rows = issue_repository.find_duplicate_candidates(
        db=db,
        category_id=category_id,
        min_lat=min_lat,
        max_lat=max_lat,
        min_lng=min_lng,
        max_lng=max_lng,
        since_dt=since_dt,
        exclude_issue_id=exclude_issue_id,
        limit=safe_limit,
    )

    query_text = f"{title} {description}"
    candidates: list[CandidateDuplicateOut] = []

    for cand_issue, cand_loc, cand_cat in rows:
        if exclude_issue_id is not None and cand_issue.id == exclude_issue_id:
            continue

        distance = haversine_distance_meters(
            latitude,
            longitude,
            float(cand_loc.latitude),
            float(cand_loc.longitude),
        )
        if distance > radius_meters:
            continue

        similarity = compute_text_similarity(
            query_text,
            f"{cand_issue.title} {cand_issue.description}",
        )
        relation_type = classify_relation(distance, similarity, radius_meters=radius_meters)
        if relation_type is None:
            continue

        submitted_at = cand_issue.submitted_at
        if submitted_at.tzinfo is None:
            submitted_at = submitted_at.replace(tzinfo=timezone.utc)

        candidates.append(
            CandidateDuplicateOut(
                issue_id=cand_issue.id,
                reference_code=cand_issue.reference_code,
                title=cand_issue.title,
                status=cand_issue.status,
                category_code=cand_cat.code,
                category_name=cand_cat.name_en,
                public_lat=float(cand_loc.public_lat),
                public_lng=float(cand_loc.public_lng),
                distance_meters=round(distance, 2),
                similarity_score=similarity,
                relation_type=relation_type,
                submitted_at=submitted_at,
            )
        )

    candidates.sort(
        key=lambda c: (
            0 if c.relation_type == "duplicate_of" else 1,
            -c.similarity_score,
            c.distance_meters,
        )
    )
    return candidates[:safe_limit]


def build_suggested_relations(
    source_issue_id: uuid.UUID,
    candidates: list[CandidateDuplicateOut],
) -> list[IssueRelation]:
    """Convert privacy-safe candidate matches into `status='suggested'` ORM relations."""
    relations: list[IssueRelation] = []
    seen_keys: set[tuple[uuid.UUID, str]] = set()

    for cand in candidates:
        if cand.issue_id == source_issue_id:
            continue
        key = (cand.issue_id, cand.relation_type)
        if key in seen_keys:
            continue
        seen_keys.add(key)

        relations.append(
            IssueRelation(
                source_issue_id=source_issue_id,
                related_issue_id=cand.issue_id,
                relation_type=cand.relation_type,
                similarity_score=cand.similarity_score,
                distance_meters=cand.distance_meters,
                status="suggested",
            )
        )
    return relations


def check_duplicates_preview(
    db: Session,
    payload: DuplicateCheckRequest,
) -> DuplicateCheckResponse:
    """Execute a read-only pre-submit duplicate check (zero database writes)."""
    category = issue_repository.get_active_category(db, payload.category_id)
    if category is None:
        raise AppError(
            code="INVALID_CATEGORY",
            message="Selected issue category does not exist or is inactive.",
            status_code=400,
        )

    candidates = find_potential_duplicates(
        db=db,
        category_id=category.id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        title=payload.title,
        description=payload.description,
        exclude_issue_id=payload.exclude_issue_id,
        radius_meters=payload.radius_meters,
        window_days=payload.window_days,
        limit=payload.limit,
    )
    duplicate_count = sum(1 for c in candidates if c.relation_type == "duplicate_of")
    related_count = sum(1 for c in candidates if c.relation_type == "related_to")

    return DuplicateCheckResponse(
        candidates=candidates,
        duplicate_count=duplicate_count,
        related_count=related_count,
        radius_meters=payload.radius_meters,
        window_days=payload.window_days,
        read_only=True,
    )
