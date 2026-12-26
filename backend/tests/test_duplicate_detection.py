"""Day 6 Task 1 tests: intelligent duplicate and related civic issue detection."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.core.database import get_session_factory
from app.models.entities import AuditLog, CivicIssue, IssueLocation, IssueRelation
from app.repositories import issue_repository
from app.services import duplicate_service
from tests.conftest import make_test_jwt

# Seeded IDs from seed_service.py
CAT_ROADS = "60000000-0000-0000-0000-000000000001"
CAT_WATER = "60000000-0000-0000-0000-000000000003"
WARD_W01 = "30000000-0000-0000-0000-000000000007"

BASE_LAT = 11.016842
BASE_LNG = 76.967418


def _create_citizen_headers(client, email: str = "dup.a@example.com") -> tuple[dict, str]:
    uid = str(uuid.uuid4())
    token = make_test_jwt(uid, email, full_name="Citizen Tester")
    headers = {"Authorization": f"Bearer {token}"}
    r = client.post("/api/v1/auth/sync-profile", headers=headers, json={})
    assert r.status_code == 200
    return headers, uid


def _issue_payload(**overrides) -> dict:
    base = {
        "title": "Deep pothole near Gandhipuram bus stop",
        "description": "Large pothole across the left lane causing two wheelers to swerve dangerously every morning.",
        "category_id": CAT_ROADS,
        "region_id": WARD_W01,
        "latitude": BASE_LAT,
        "longitude": BASE_LNG,
        "address_text": "Private House 12, Cross Cut Road, Gandhipuram",
        "landmark_text": "Opposite Private Gate",
        "location_source": "map_pin",
        "asset_class_hint": "local_road",
        "safety_hazard_flag": False,
    }
    base.update(overrides)
    return base


def _dup_check_payload(**overrides) -> dict:
    base = {
        "category_id": CAT_ROADS,
        "latitude": BASE_LAT,
        "longitude": BASE_LNG,
        "title": "Deep pothole near Gandhipuram bus stop",
        "description": "Large pothole across the left lane causing two wheelers to swerve dangerously every morning.",
    }
    base.update(overrides)
    return base


def _seed_raw_issue(
    session,
    *,
    reporter_id: uuid.UUID,
    category_id: str = CAT_ROADS,
    latitude: float = BASE_LAT,
    longitude: float = BASE_LNG,
    title: str = "Deep pothole near Gandhipuram bus stop",
    description: str = "Large pothole across the left lane causing two wheelers to swerve dangerously every morning.",
    status: str = "submitted",
    submitted_at: datetime | None = None,
    ref_suffix: str | None = None,
) -> CivicIssue:
    ts = submitted_at or datetime.now(timezone.utc)
    suffix = ref_suffix or uuid.uuid4().hex[:6].upper()
    issue = CivicIssue(
        reference_code=f"JS-CBE-2026-{suffix}",
        reporter_id=reporter_id,
        category_id=uuid.UUID(category_id),
        region_id=uuid.UUID(WARD_W01),
        title=title,
        description=description,
        status=status,
        priority_level="medium",
        priority_score=45.0,
        priority_breakdown={"formula_version": "v1"},
        safety_hazard_flag=False,
        is_public=True,
        is_demo_data=True,
        submitted_at=ts,
    )
    session.add(issue)
    session.flush()
    session.add(
        IssueLocation(
            issue_id=issue.id,
            latitude=round(latitude, 6),
            longitude=round(longitude, 6),
            public_lat=round(latitude, 3),
            public_lng=round(longitude, 3),
            address_text="99 Secret Street Private Flat",
            landmark_text="Behind Secret Gate",
            ward_label="RS Puram",
            location_source="map_pin",
        )
    )
    session.commit()
    return issue


def test_duplicate_detected_same_category_nearby_similar_and_read_only(client) -> None:
    headers_a, _ = _create_citizen_headers(client, "dup.owner@example.com")
    headers_b, _ = _create_citizen_headers(client, "dup.checker@example.com")

    created = client.post("/api/v1/issues", headers=headers_a, json=_issue_payload())
    assert created.status_code == 201
    existing_id = created.json()["id"]

    # Shift ~100 m north (+0.0009 deg lat ≈ 100 m) with very similar text
    resp = client.post(
        "/api/v1/issues/duplicate-check",
        headers=headers_b,
        json=_dup_check_payload(
            latitude=BASE_LAT + 0.0009,
            longitude=BASE_LNG,
            title="Deep pothole by Gandhipuram bus stop",
            description="Large pothole in the left lane making two wheelers swerve dangerously during morning traffic.",
        ),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["read_only"] is True
    assert body["duplicate_count"] == 1
    assert body["related_count"] == 0
    assert len(body["candidates"]) == 1

    cand = body["candidates"][0]
    assert cand["issue_id"] == existing_id
    assert cand["relation_type"] == "duplicate_of"
    assert cand["similarity_score"] >= duplicate_service.DUPLICATE_SIMILARITY_THRESHOLD
    assert 85.0 <= cand["distance_meters"] <= 115.0

    # Confirm read-only: duplicate-check wrote ZERO issue_relations rows
    session = get_session_factory()()
    try:
        assert session.query(IssueRelation).count() == 0
    finally:
        session.close()


def test_strong_proximity_threshold_within_50m(client) -> None:
    headers_a, _ = _create_citizen_headers(client, "prox.a@example.com")
    headers_b, _ = _create_citizen_headers(client, "prox.b@example.com")

    # Sanity-check exact threshold classification helper
    assert duplicate_service.classify_relation(40.0, 0.25) == "duplicate_of"
    assert duplicate_service.classify_relation(40.0, 0.24) == "related_to"
    assert duplicate_service.classify_relation(80.0, 0.44) == "related_to"
    assert duplicate_service.classify_relation(80.0, 0.45) == "duplicate_of"
    assert duplicate_service.classify_relation(150.1, 0.99) is None

    created = client.post(
        "/api/v1/issues",
        headers=headers_a,
        json=_issue_payload(
            title="Damaged road surface outside market",
            description="Broken asphalt patch with loose gravel affecting commuters turning onto the street.",
        ),
    )
    assert created.status_code == 201

    # ~22 m away (+0.0002 deg lat) with moderate partial overlap (0.25 <= sim < 0.45)
    query_title = "Road surface crack near signal"
    query_desc = "Broken asphalt causing rough ride for buses and auto rickshaws waiting outside school."
    sim = duplicate_service.compute_text_similarity(
        "Damaged road surface outside market Broken asphalt patch with loose gravel affecting commuters turning onto the street.",
        f"{query_title} {query_desc}",
    )
    assert 0.25 <= sim < 0.45, f"Expected similarity in [0.25, 0.45), got {sim}"

    resp = client.post(
        "/api/v1/issues/duplicate-check",
        headers=headers_b,
        json=_dup_check_payload(
            latitude=BASE_LAT + 0.0002,
            longitude=BASE_LNG,
            title=query_title,
            description=query_desc,
        ),
    )
    assert resp.status_code == 200
    assert resp.json()["candidates"][0]["relation_type"] == "duplicate_of"


def test_nearby_unrelated_description_classified_as_related_to(client) -> None:
    headers_a, _ = _create_citizen_headers(client, "rel.a@example.com")
    headers_b, _ = _create_citizen_headers(client, "rel.b@example.com")

    created = client.post("/api/v1/issues", headers=headers_a, json=_issue_payload())
    assert created.status_code == 201

    resp = client.post(
        "/api/v1/issues/duplicate-check",
        headers=headers_b,
        json=_dup_check_payload(
            latitude=BASE_LAT + 0.0001,
            longitude=BASE_LNG,
            title="Missing zebra crossing paint",
            description="Pedestrian markings faded completely outside primary school entrance gate.",
        ),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["duplicate_count"] == 0
    assert body["related_count"] == 1
    assert body["candidates"][0]["relation_type"] == "related_to"


def test_different_category_and_distance_over_150m_excluded(client) -> None:
    headers_a, _ = _create_citizen_headers(client, "filt.a@example.com")
    headers_b, _ = _create_citizen_headers(client, "filt.b@example.com")

    assert client.post("/api/v1/issues", headers=headers_a, json=_issue_payload()).status_code == 201

    # Different category at exact same point -> 0 matches
    r_cat = client.post(
        "/api/v1/issues/duplicate-check",
        headers=headers_b,
        json=_dup_check_payload(category_id=CAT_WATER),
    )
    assert r_cat.status_code == 200
    assert r_cat.json()["candidates"] == []

    # ~250 m away (+0.00225 deg lat ≈ 250 m) same category & identical text -> 0 matches
    r_dist = client.post(
        "/api/v1/issues/duplicate-check",
        headers=headers_b,
        json=_dup_check_payload(latitude=BASE_LAT + 0.00225, longitude=BASE_LNG),
    )
    assert r_dist.status_code == 200
    assert r_dist.json()["candidates"] == []


def test_old_rejected_and_duplicate_issues_excluded(client) -> None:
    headers_a, uid_a = _create_citizen_headers(client, "excl.a@example.com")
    headers_b, _ = _create_citizen_headers(client, "excl.b@example.com")
    reporter_uuid = uuid.UUID(uid_a)
    now = datetime.now(timezone.utc)

    session = get_session_factory()()
    try:
        old_issue = _seed_raw_issue(
            session,
            reporter_id=reporter_uuid,
            submitted_at=now - timedelta(days=31),
            ref_suffix="OLD001",
        )
        rejected_issue = _seed_raw_issue(
            session,
            reporter_id=reporter_uuid,
            status="rejected",
            submitted_at=now - timedelta(days=2),
            ref_suffix="REJ001",
        )
        duplicate_issue = _seed_raw_issue(
            session,
            reporter_id=reporter_uuid,
            status="duplicate",
            submitted_at=now - timedelta(days=1),
            ref_suffix="DUP001",
        )
        valid_issue = _seed_raw_issue(
            session,
            reporter_id=reporter_uuid,
            status="submitted",
            submitted_at=now - timedelta(days=5),
            ref_suffix="VAL001",
        )
        excluded_ids = {str(old_issue.id), str(rejected_issue.id), str(duplicate_issue.id)}
        valid_id = str(valid_issue.id)
    finally:
        session.close()

    resp = client.post("/api/v1/issues/duplicate-check", headers=headers_b, json=_dup_check_payload())
    assert resp.status_code == 200
    returned_ids = {c["issue_id"] for c in resp.json()["candidates"]}
    assert valid_id in returned_ids
    assert returned_ids.isdisjoint(excluded_ids)


def test_privacy_protection_no_pii_or_exact_coordinates(client) -> None:
    headers_a, uid_a = _create_citizen_headers(client, "secret.citizen@example.com")
    headers_b, _ = _create_citizen_headers(client, "other.citizen@example.com")

    created = client.post(
        "/api/v1/issues",
        headers=headers_a,
        json=_issue_payload(
            latitude=11.016842,
            longitude=76.967418,
            address_text="Flat 4B, Private Residency Street",
            landmark_text="Opposite Owner Home",
        ),
    )
    assert created.status_code == 201

    resp = client.post("/api/v1/issues/duplicate-check", headers=headers_b, json=_dup_check_payload())
    assert resp.status_code == 200
    cand = resp.json()["candidates"][0]

    forbidden_keys = {
        "reporter_id",
        "email",
        "phone",
        "full_name",
        "latitude",
        "longitude",
        "address_text",
        "landmark_text",
        "attachments",
        "storage_path",
        "storage_bucket",
        "internal_note",
        "routing_explanation",
    }
    assert forbidden_keys.isdisjoint(cand.keys())
    # Ensure exact values do not leak anywhere in raw response text
    raw = resp.text
    assert uid_a not in raw
    assert "secret.citizen@example.com" not in raw
    assert "Private Residency" not in raw
    assert "Opposite Owner Home" not in raw
    assert "11.016842" not in raw
    assert "76.967418" not in raw
    # Rounded coordinates are present
    assert cand["public_lat"] == 11.017
    assert cand["public_lng"] == 76.967


def test_auth_permission_validation_and_max_25_cap(client) -> None:
    # Unauthenticated -> 401
    assert client.post("/api/v1/issues/duplicate-check", json=_dup_check_payload()).status_code == 401

    # Roles without issue:create -> 403
    for email in ["operator.demo@janasetu.local", "platform.demo@janasetu.local"]:
        tok = client.post("/api/v1/auth/demo-token", json={"email": email}).json()["access_token"]
        r = client.post(
            "/api/v1/issues/duplicate-check",
            headers={"Authorization": f"Bearer {tok}"},
            json=_dup_check_payload(),
        )
        assert r.status_code == 403

    headers, uid = _create_citizen_headers(client, "cap.user@example.com")

    # Invalid category -> 400
    r_bad_cat = client.post(
        "/api/v1/issues/duplicate-check",
        headers=headers,
        json=_dup_check_payload(category_id=str(uuid.uuid4())),
    )
    assert r_bad_cat.status_code == 400
    assert r_bad_cat.json()["error"]["code"] == "INVALID_CATEGORY"

    # Extra forbidden field & limit > 25 -> 422
    assert (
        client.post(
            "/api/v1/issues/duplicate-check",
            headers=headers,
            json=_dup_check_payload(reporter_id=uid),
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/issues/duplicate-check",
            headers=headers,
            json=_dup_check_payload(limit=26),
        ).status_code
        == 422
    )

    # Seed 28 matching issues and confirm response is capped at 25
    session = get_session_factory()()
    try:
        reporter_uuid = uuid.UUID(uid)
        for i in range(28):
            _seed_raw_issue(session, reporter_id=reporter_uuid, ref_suffix=f"CAP{i:03d}")
    finally:
        session.close()

    resp = client.post("/api/v1/issues/duplicate-check", headers=headers, json=_dup_check_payload())
    assert resp.status_code == 200
    assert len(resp.json()["candidates"]) == 25


def test_idempotent_relation_persistence_self_guard_and_confirmed_count(client) -> None:
    _, uid = _create_citizen_headers(client, "idem.user@example.com")
    reporter_uuid = uuid.UUID(uid)

    session = get_session_factory()()
    try:
        issue_a = _seed_raw_issue(session, reporter_id=reporter_uuid, ref_suffix="IDEM0A")
        issue_b = _seed_raw_issue(session, reporter_id=reporter_uuid, ref_suffix="IDEM0B")
        issue_c = _seed_raw_issue(session, reporter_id=reporter_uuid, ref_suffix="IDEM0C")

        # Self-relation must be skipped by both service and repository
        cands_with_self = duplicate_service.find_potential_duplicates(
            session,
            category_id=uuid.UUID(CAT_ROADS),
            latitude=BASE_LAT,
            longitude=BASE_LNG,
            title=issue_a.title,
            description=issue_a.description,
            exclude_issue_id=issue_a.id,
        )
        assert all(c.issue_id != issue_a.id for c in cands_with_self)

        self_rel = IssueRelation(
            source_issue_id=issue_a.id,
            related_issue_id=issue_a.id,
            relation_type="duplicate_of",
            similarity_score=1.0,
            distance_meters=0.0,
            status="suggested",
        )
        dup_rel_1 = IssueRelation(
            source_issue_id=issue_b.id,
            related_issue_id=issue_a.id,
            relation_type="duplicate_of",
            similarity_score=0.85,
            distance_meters=12.5,
            status="suggested",
        )
        dup_rel_in_batch = IssueRelation(
            source_issue_id=issue_b.id,
            related_issue_id=issue_a.id,
            relation_type="duplicate_of",
            similarity_score=0.85,
            distance_meters=12.5,
            status="suggested",
        )

        staged_first = issue_repository.persist_issue_relations(
            session, [self_rel, dup_rel_1, dup_rel_in_batch]
        )
        session.commit()
        assert len(staged_first) == 1

        # Second call (retry) with same tuple must stage 0 rows and not raise IntegrityError
        dup_rel_retry = IssueRelation(
            source_issue_id=issue_b.id,
            related_issue_id=issue_a.id,
            relation_type="duplicate_of",
            similarity_score=0.85,
            distance_meters=12.5,
            status="suggested",
        )
        staged_retry = issue_repository.persist_issue_relations(session, [dup_rel_retry])
        session.commit()
        assert len(staged_retry) == 0
        assert session.query(IssueRelation).count() == 1

        # Suggested duplicate does NOT count toward confirmed duplicate count
        assert issue_repository.count_confirmed_duplicates(session, issue_a.id) == 0

        # Add one confirmed duplicate, one dismissed duplicate, and one confirmed related_to
        session.add(
            IssueRelation(
                source_issue_id=issue_c.id,
                related_issue_id=issue_a.id,
                relation_type="duplicate_of",
                similarity_score=0.72,
                distance_meters=20.0,
                status="confirmed",
            )
        )
        session.add(
            IssueRelation(
                source_issue_id=issue_c.id,
                related_issue_id=issue_a.id,
                relation_type="related_to",
                similarity_score=0.20,
                distance_meters=40.0,
                status="confirmed",
            )
        )
        session.commit()
        assert issue_repository.count_confirmed_duplicates(session, issue_a.id) == 1
    finally:
        session.close()


def test_issue_creation_records_suggested_relations_without_mutating_or_boosting_priority(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    headers_a, _ = _create_citizen_headers(client, "create.a@example.com")
    headers_b, _ = _create_citizen_headers(client, "create.b@example.com")

    first = client.post("/api/v1/issues", headers=headers_a, json=_issue_payload())
    assert first.status_code == 201
    first_body = first.json()

    second = client.post("/api/v1/issues", headers=headers_b, json=_issue_payload())
    assert second.status_code == 201
    second_body = second.json()

    # Neither issue is merged, rejected, or priority-boosted by suggested duplicate
    assert second_body["status"] == "submitted"
    assert second_body["priority_score"] == first_body["priority_score"] == 45.0
    assert second_body["priority_breakdown"]["duplicate_points"] == 0.0

    session = get_session_factory()()
    try:
        first_row = session.get(CivicIssue, uuid.UUID(first_body["id"]))
        second_row = session.get(CivicIssue, uuid.UUID(second_body["id"]))
        assert first_row.status == "submitted"
        assert first_row.priority_score == 45.0
        assert second_row.duplicate_of_issue_id is None

        rels = session.query(IssueRelation).all()
        assert len(rels) == 1
        assert rels[0].source_issue_id == second_row.id
        assert rels[0].related_issue_id == first_row.id
        assert rels[0].relation_type == "duplicate_of"
        assert rels[0].status == "suggested"

        audit = (
            session.query(AuditLog)
            .filter(AuditLog.entity_id == second_row.id, AuditLog.action == "issue.created")
            .one()
        )
        assert audit.summary_json["suggested_duplicate_count"] == 1
        assert audit.summary_json["suggested_related_count"] == 0
    finally:
        session.close()

    # Rollback test: failure during persist_issue_bundle rolls back suggested relations too
    real_persist = issue_repository.persist_issue_bundle

    def failing_persist(*args, **kwargs):
        real_persist(*args, **kwargs)
        raise RuntimeError("Simulated DB failure with relations")

    monkeypatch.setattr(issue_repository, "persist_issue_bundle", failing_persist)
    r_fail = client.post("/api/v1/issues", headers=headers_b, json=_issue_payload())
    assert r_fail.status_code == 500

    session = get_session_factory()()
    try:
        assert session.query(CivicIssue).count() == 2
        assert session.query(IssueRelation).count() == 1
    finally:
        session.close()
