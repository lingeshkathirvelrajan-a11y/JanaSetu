"""Day 6 Task 2 tests: deterministic v2 civic issue priority calculation."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.core.database import get_session_factory
from app.models.entities import CivicIssue, IssueLocation, IssueRelation
from app.services import issue_service, priority_service
from tests.conftest import make_test_jwt

CAT_ROADS = "60000000-0000-0000-0000-000000000001"  # base_severity = 3
CAT_WATER = "60000000-0000-0000-0000-000000000003"  # base_severity = 4
WARD_W01 = "30000000-0000-0000-0000-000000000007"


def _create_citizen_headers(client, email: str = "prio.user@example.com") -> tuple[dict, str]:
    uid = str(uuid.uuid4())
    token = make_test_jwt(uid, email, full_name="Priority Tester")
    headers = {"Authorization": f"Bearer {token}"}
    r = client.post("/api/v1/auth/sync-profile", headers=headers, json={})
    assert r.status_code == 200
    return headers, uid


def _seed_issue(
    session,
    *,
    reporter_id: uuid.UUID,
    category_id: str = CAT_ROADS,
    safety_hazard_flag: bool = False,
    submitted_at: datetime | None = None,
    suffix: str | None = None,
) -> CivicIssue:
    ts = submitted_at or datetime.now(timezone.utc)
    issue = CivicIssue(
        reference_code=f"JS-CBE-2026-{suffix or uuid.uuid4().hex[:6].upper()}",
        reporter_id=reporter_id,
        category_id=uuid.UUID(category_id),
        region_id=uuid.UUID(WARD_W01),
        title="Priority test civic issue",
        description="Synthetic civic issue used purely to verify v2 priority calculations.",
        status="submitted",
        priority_level="medium",
        priority_score=45.0,
        priority_breakdown={"formula_version": "v2"},
        safety_hazard_flag=safety_hazard_flag,
        is_public=True,
        is_demo_data=True,
        submitted_at=ts,
    )
    session.add(issue)
    session.flush()
    session.add(
        IssueLocation(
            issue_id=issue.id,
            latitude=11.016842,
            longitude=76.967418,
            public_lat=11.017,
            public_lng=76.967,
            location_source="map_pin",
        )
    )
    session.commit()
    return issue


@pytest.mark.parametrize(
    ("severity", "expected_score", "expected_level"),
    [
        (1, 15.0, "low"),
        (2, 30.0, "low"),
        (3, 45.0, "medium"),
        (4, 60.0, "high"),
    ],
)
def test_all_four_base_severities_and_v2_breakdown_keys(
    severity: int, expected_score: float, expected_level: str
) -> None:
    level, score, breakdown = priority_service.compute_priority(
        base_severity=severity,
        safety_hazard_flag=False,
    )
    assert level == expected_level
    assert score == expected_score
    assert breakdown == {
        "formula_version": "v2",
        "base_severity": severity,
        "severity_points": expected_score,
        "safety_hazard_flag": False,
        "safety_hazard_points": 0.0,
        "linked_duplicate_count": 0,
        "duplicate_points": 0.0,
        "age_days": 0.0,
        "age_points": 0.0,
        "raw_total": expected_score,
        "total_score": expected_score,
    }


def test_hazard_bonus_and_duplicate_and_age_caps_and_total_clamp() -> None:
    # Hazard bonus (+25)
    level, score, bd = priority_service.compute_priority(3, safety_hazard_flag=True)
    assert score == 70.0 and level == "high"
    assert bd["safety_hazard_flag"] is True and bd["safety_hazard_points"] == 25.0

    # Duplicate bonus: 1 -> +5, 3 -> +15, 6 -> capped at +15
    _, s1, bd1 = priority_service.compute_priority(2, False, linked_duplicate_count=1)
    assert s1 == 35.0 and bd1["duplicate_points"] == 5.0
    _, s3, bd3 = priority_service.compute_priority(2, False, linked_duplicate_count=3)
    assert s3 == 45.0 and bd3["duplicate_points"] == 15.0
    _, s6, bd6 = priority_service.compute_priority(2, False, linked_duplicate_count=6)
    assert s6 == 45.0 and bd6["duplicate_points"] == 15.0
    assert bd6["linked_duplicate_count"] == 6

    # Age bonus: 10 days -> +5, 40 days -> capped at +10
    _, a10, bda10 = priority_service.compute_priority(2, False, age_days=10.0)
    assert a10 == 35.0 and bda10["age_points"] == 5.0
    _, a40, bda40 = priority_service.compute_priority(2, False, age_days=40.0)
    assert a40 == 40.0 and bda40["age_points"] == 10.0

    # Combined score exceeding 100 is clamped to 100 while preserving raw_total
    level_max, score_max, bd_max = priority_service.compute_priority(
        base_severity=4,
        safety_hazard_flag=True,
        linked_duplicate_count=5,
        age_days=30.0,
    )
    assert bd_max["raw_total"] == 110.0
    assert score_max == 100.0
    assert bd_max["total_score"] == 100.0
    assert level_max == "critical"


def test_negative_values_clamped_safely() -> None:
    level, score, bd = priority_service.compute_priority(
        base_severity=-2,
        safety_hazard_flag=False,
        linked_duplicate_count=-4,
        age_days=-12.5,
    )
    assert level == "low"
    assert score == 0.0
    assert bd["base_severity"] == 0
    assert bd["linked_duplicate_count"] == 0
    assert bd["duplicate_points"] == 0.0
    assert bd["age_days"] == 0.0
    assert bd["age_points"] == 0.0
    assert bd["total_score"] == 0.0


@pytest.mark.parametrize(
    ("score", "expected_band"),
    [
        (0.0, "low"),
        (34.99, "low"),
        (35.0, "medium"),
        (59.99, "medium"),
        (60.0, "high"),
        (79.99, "high"),
        (80.0, "critical"),
        (100.0, "critical"),
    ],
)
def test_exact_priority_band_boundaries(score: float, expected_band: str) -> None:
    assert priority_service.classify_priority_level(score) == expected_band


def test_recalculate_counts_only_confirmed_duplicates_no_double_counting(client) -> None:
    _, uid = _create_citizen_headers(client, "recalc.user@example.com")
    reporter = uuid.UUID(uid)
    now = datetime.now(timezone.utc)

    session = get_session_factory()()
    try:
        canonical = _seed_issue(
            session,
            reporter_id=reporter,
            category_id=CAT_ROADS,
            safety_hazard_flag=False,
            submitted_at=now - timedelta(days=10),
            suffix="CANON1",
        )
        # Create 6 other issues to link with various relation types and statuses
        others = [_seed_issue(session, reporter_id=reporter, suffix=f"OTH00{i}") for i in range(6)]

        # 2 confirmed duplicate_of pointing TO canonical -> +10 pts
        session.add(IssueRelation(source_issue_id=others[0].id, related_issue_id=canonical.id, relation_type="duplicate_of", status="confirmed", similarity_score=0.80, distance_meters=10.0))
        session.add(IssueRelation(source_issue_id=others[1].id, related_issue_id=canonical.id, relation_type="duplicate_of", status="confirmed", similarity_score=0.75, distance_meters=25.0))
        # Suggested duplicate_of -> MUST contribute 0
        session.add(IssueRelation(source_issue_id=others[2].id, related_issue_id=canonical.id, relation_type="duplicate_of", status="suggested", similarity_score=0.70, distance_meters=30.0))
        # Dismissed duplicate_of -> MUST contribute 0
        session.add(IssueRelation(source_issue_id=others[3].id, related_issue_id=canonical.id, relation_type="duplicate_of", status="dismissed", similarity_score=0.60, distance_meters=40.0))
        # Confirmed related_to -> MUST contribute 0
        session.add(IssueRelation(source_issue_id=others[4].id, related_issue_id=canonical.id, relation_type="related_to", status="confirmed", similarity_score=0.20, distance_meters=50.0))
        # Outgoing confirmed duplicate_of FROM canonical -> MUST NOT double-count on canonical
        session.add(IssueRelation(source_issue_id=canonical.id, related_issue_id=others[5].id, relation_type="duplicate_of", status="confirmed", similarity_score=0.90, distance_meters=5.0))
        session.commit()

        # base_severity=3 (45) + safety (0) + 2 confirmed dups (10) + 10 days age (5) = 60 -> high
        level, score, bd = priority_service.recalculate_issue_priority(
            session, canonical, base_severity=3, now=now
        )
        assert bd["formula_version"] == "v2"
        assert bd["linked_duplicate_count"] == 2
        assert bd["duplicate_points"] == 10.0
        assert bd["age_points"] == 5.0
        assert score == 60.0
        assert level == "high"
    finally:
        session.close()


def test_citizen_issue_creation_uses_v2_with_zero_dup_and_age_and_wrapper_matches(client) -> None:
    headers_a, _ = _create_citizen_headers(client, "sub.a@example.com")
    headers_b, _ = _create_citizen_headers(client, "sub.b@example.com")

    payload = {
        "title": "Burst water pipeline near bus stand",
        "description": "Continuous clean water leakage flooding the roadside footpath near Gandhipuram.",
        "category_id": CAT_WATER,
        "region_id": WARD_W01,
        "latitude": 11.016842,
        "longitude": 76.967418,
        "location_source": "map_pin",
        "asset_class_hint": "water_pipeline",
        "safety_hazard_flag": True,
    }
    first = client.post("/api/v1/issues", headers=headers_a, json=payload)
    assert first.status_code == 201
    b1 = first.json()

    # Water base_severity=4 (60) + hazard (25) + 0 dup + 0 age = 85 -> critical
    assert b1["priority_score"] == 85.0
    assert b1["priority_level"] == "critical"
    assert b1["priority_breakdown"]["formula_version"] == "v2"
    assert b1["priority_breakdown"]["linked_duplicate_count"] == 0
    assert b1["priority_breakdown"]["duplicate_points"] == 0.0
    assert b1["priority_breakdown"]["age_days"] == 0.0
    assert b1["priority_breakdown"]["age_points"] == 0.0
    assert b1["priority_breakdown"]["raw_total"] == 85.0
    assert b1["priority_breakdown"]["total_score"] == 85.0

    # Submitting a suggested duplicate must NOT raise priority score
    second = client.post("/api/v1/issues", headers=headers_b, json=payload)
    assert second.status_code == 201
    b2 = second.json()
    assert b2["priority_score"] == 85.0
    assert b2["priority_breakdown"]["linked_duplicate_count"] == 0
    assert b2["priority_breakdown"]["duplicate_points"] == 0.0

    # Backwards-compatible wrapper produces identical v2 output
    assert issue_service.compute_initial_priority(4, True) == priority_service.compute_priority(4, True, 0, 0.0)
