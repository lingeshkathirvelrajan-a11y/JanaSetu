"""Day 11 Task 1 tests: zero-PII Public Transparency APIs & privacy-leak guarantees."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.models.entities import (
    CitizenFeedback,
    CivicIssue,
    IssueAttachment,
    IssueCommunication,
    IssueLocation,
    IssueStatusHistory,
    ResolutionEvidence,
    Role,
    User,
    UserProfile,
    UserRole,
    VerificationRecord,
)

CAT_ROADS = "60000000-0000-0000-0000-000000000001"
CAT_WATER = "60000000-0000-0000-0000-000000000003"
REGION_W01 = "30000000-0000-0000-0000-000000000007"
REGION_W02 = "30000000-0000-0000-0000-000000000008"
DEPT_ROADS = "50000000-0000-0000-0000-000000000001"
DEPT_WATER = "50000000-0000-0000-0000-000000000004"

DEMO_CITIZEN_ID = "a0000000-0000-0000-0000-000000000001"
DEMO_ROADS_OP_ID = "a0000000-0000-0000-0000-000000000002"
DEMO_ROADS_SUP_ID = "a0000000-0000-0000-0000-000000000003"

# Sentinel values that must NEVER appear in any /api/v1/public/* response
SECRET_EMAIL = "citizen.demo@janasetu.local"
SECRET_PHONE = "9876543210"
SECRET_ADDRESS = "42 Private Doorstep Lane, RS Puram"
SECRET_TITLE = "PII-SENTINEL-TITLE-CALL-9876543210"
SECRET_DESC = "PII-SENTINEL-DESC-private@example.com"
SECRET_INTERNAL_NOTE = "INTERNAL-ONLY-STAFF-MEMO-XYZ"
SECRET_STORAGE_PATH = "evidence/secret/private_uuid_object.jpg"
SECRET_REPORTER_COMMENT = "REPORTER-PRIVATE-COMMENT-SENTINEL"
SECRET_COMMUNITY_COMMENT = "COMMUNITY-RAW-COMMENT-SENTINEL"
SECRET_VERIFIER_REMARKS = "INTERNAL-VERIFIER-REMARKS-SENTINEL"

FORBIDDEN_KEYS = {
    "email",
    "phone",
    "full_name",
    "reporter_id",
    "user_id",
    "assigned_operator_id",
    "verifier_id",
    "verifier_name",
    "changed_by",
    "latitude",
    "longitude",
    "address_text",
    "is_internal",
    "internal_note",
    "storage_path",
    "storage_bucket",
    "signed_url",
    "description",
    "title",
}


def _collect_keys(obj: object, out: set[str]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.add(str(k))
            _collect_keys(v, out)
    elif isinstance(obj, list):
        for item in obj:
            _collect_keys(item, out)


def _assert_zero_pii(payload: dict, *, raw_text: str, allow_project_description: bool = False) -> None:
    keys: set[str] = set()
    _collect_keys(payload, keys)
    forbidden = FORBIDDEN_KEYS - {"description"} if allow_project_description else FORBIDDEN_KEYS
    leaked_keys = keys & forbidden
    assert not leaked_keys, f"Forbidden PII/internal keys leaked: {leaked_keys}"

    for sentinel in (
        SECRET_EMAIL,
        SECRET_PHONE,
        SECRET_ADDRESS,
        SECRET_TITLE,
        SECRET_DESC,
        SECRET_INTERNAL_NOTE,
        SECRET_STORAGE_PATH,
        SECRET_REPORTER_COMMENT,
        SECRET_COMMUNITY_COMMENT,
        SECRET_VERIFIER_REMARKS,
        DEMO_CITIZEN_ID,
        DEMO_ROADS_OP_ID,
        DEMO_ROADS_SUP_ID,
        "11.016842",
        "76.967418",
    ):
        assert sentinel not in raw_text, f"Leaked sentinel value in public payload: {sentinel}"


def _seed_public_and_private_issues(session) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    # Add phone to demo citizen profile to verify phone never leaks
    prof = session.get(UserProfile, uuid.UUID(DEMO_CITIZEN_ID))
    if prof:
        prof.phone = SECRET_PHONE

    cit_role = session.query(Role).filter_by(code="citizen").one()
    other_cit = session.query(User).filter_by(email="pubtest.comm@janasetu.local").one_or_none()
    if other_cit is None:
        other_cit = User(
            id=uuid.UUID("d0000000-0000-0000-0000-000000000001"),
            email="pubtest.comm@janasetu.local",
            is_active=True,
            is_demo_account=True,
        )
        session.add(other_cit)
        session.flush()
        session.add(UserProfile(user_id=other_cit.id, full_name="Other Citizen"))
        session.add(UserRole(user_id=other_cit.id, role_id=cit_role.id, is_active=True))

    now = datetime.now(timezone.utc)

    # Public resolved Roads issue with full history, evidence, verification, reporter & community feedback
    pub_resolved = CivicIssue(
        reference_code="JS-CBE-2026-990001",
        reporter_id=uuid.UUID(DEMO_CITIZEN_ID),
        category_id=uuid.UUID(CAT_ROADS),
        region_id=uuid.UUID(REGION_W01),
        current_department_id=uuid.UUID(DEPT_ROADS),
        assigned_operator_id=uuid.UUID(DEMO_ROADS_OP_ID),
        title=SECRET_TITLE,
        description=SECRET_DESC,
        status="resolved",
        priority_level="high",
        priority_score=70.0,
        priority_breakdown={"formula_version": "v2"},
        safety_hazard_flag=True,
        is_public=True,
        is_demo_data=True,
        submitted_at=now - timedelta(hours=24),
        resolved_at=now,
    )
    # Public open Water issue
    pub_open = CivicIssue(
        reference_code="JS-CBE-2026-990002",
        reporter_id=uuid.UUID(DEMO_CITIZEN_ID),
        category_id=uuid.UUID(CAT_WATER),
        region_id=uuid.UUID(REGION_W02),
        current_department_id=uuid.UUID(DEPT_WATER),
        title=SECRET_TITLE,
        description=SECRET_DESC,
        status="in_progress",
        priority_level="critical",
        priority_score=85.0,
        priority_breakdown={"formula_version": "v2"},
        safety_hazard_flag=True,
        is_public=True,
        is_demo_data=True,
        submitted_at=now - timedelta(hours=12),
    )
    # Private issue (must NEVER appear in any public endpoint)
    priv_issue = CivicIssue(
        reference_code="JS-CBE-2026-990099",
        reporter_id=uuid.UUID(DEMO_CITIZEN_ID),
        category_id=uuid.UUID(CAT_ROADS),
        region_id=uuid.UUID(REGION_W01),
        current_department_id=uuid.UUID(DEPT_ROADS),
        title=SECRET_TITLE,
        description=SECRET_DESC,
        status="submitted",
        priority_level="low",
        priority_score=20.0,
        priority_breakdown={"formula_version": "v2"},
        safety_hazard_flag=False,
        is_public=False,
        is_demo_data=True,
        submitted_at=now,
    )
    session.add_all([pub_resolved, pub_open, priv_issue])
    session.flush()

    for iss in (pub_resolved, pub_open, priv_issue):
        session.add(
            IssueLocation(
                issue_id=iss.id,
                latitude=11.016842,
                longitude=76.967418,
                public_lat=11.017,
                public_lng=76.967,
                address_text=SECRET_ADDRESS,
                location_source="map_pin",
            )
        )

    session.add(
        IssueAttachment(
            issue_id=pub_resolved.id,
            uploaded_by=uuid.UUID(DEMO_CITIZEN_ID),
            storage_bucket=get_settings().storage_bucket_private,
            storage_path=SECRET_STORAGE_PATH,
            mime_type="image/jpeg",
            file_size_bytes=1024,
            sha256_hash="b" * 64,
            is_public_permitted=False,
        )
    )
    ev = ResolutionEvidence(
        issue_id=pub_resolved.id,
        submitted_by=uuid.UUID(DEMO_ROADS_OP_ID),
        storage_bucket=get_settings().storage_bucket_private,
        storage_path=f"res/{SECRET_STORAGE_PATH}",
        mime_type="image/jpeg",
        file_size_bytes=2048,
        sha256_hash="c" * 64,
        work_summary="Sealed pothole.",
        is_public_permitted=False,
    )
    session.add(ev)
    session.flush()
    session.add(
        VerificationRecord(
            issue_id=pub_resolved.id,
            evidence_id=ev.id,
            verifier_id=uuid.UUID(DEMO_ROADS_SUP_ID),
            decision="approved",
            checklist_json={},
            remarks=SECRET_VERIFIER_REMARKS,
        )
    )
    session.add(
        IssueStatusHistory(
            issue_id=pub_resolved.id,
            from_status="pending_verification",
            to_status="resolved",
            changed_by=uuid.UUID(DEMO_ROADS_SUP_ID),
            public_note="Resolved.",
            internal_note=SECRET_INTERNAL_NOTE,
        )
    )
    session.add(
        IssueCommunication(
            issue_id=pub_resolved.id,
            sender_id=uuid.UUID(DEMO_ROADS_SUP_ID),
            sender_role_label="Supervisor",
            message_text=SECRET_INTERNAL_NOTE,
            is_internal=True,
        )
    )
    session.add(
        CitizenFeedback(
            issue_id=pub_resolved.id,
            user_id=uuid.UUID(DEMO_CITIZEN_ID),
            feedback_type="reporter",
            rating=1,
            is_satisfied=False,
            comment=SECRET_REPORTER_COMMENT,
        )
    )
    session.add(
        CitizenFeedback(
            issue_id=pub_resolved.id,
            user_id=other_cit.id,
            feedback_type="community",
            rating=5,
            is_satisfied=True,
            comment=SECRET_COMMUNITY_COMMENT,
        )
    )
    session.commit()
    return pub_resolved.id, pub_open.id, priv_issue.id


def test_public_transparency_endpoints_filters_aggregates_and_zero_pii(client) -> None:
    session = get_session_factory()()
    try:
        pub_res_id, _, priv_id = _seed_public_and_private_issues(session)
    finally:
        session.close()

    # 1. /public/stats (unauthenticated)
    stats_res = client.get("/api/v1/public/stats")
    assert stats_res.status_code == 200, stats_res.text
    stats = stats_res.json()
    _assert_zero_pii(stats, raw_text=stats_res.text)
    assert stats["total_issues"] == 2
    assert stats["resolved_issues"] == 1
    assert stats["in_progress_issues"] == 1
    assert stats["data_notice"]

    # 2. /public/map (unauthenticated + category filter + rounded coords only)
    map_res = client.get("/api/v1/public/map")
    assert map_res.status_code == 200, map_res.text
    map_body = map_res.json()
    _assert_zero_pii(map_body, raw_text=map_res.text)
    assert map_body["total"] == 2
    assert "JS-CBE-2026-990099" not in map_res.text
    assert map_body["items"][0]["public_lat"] == 11.017
    assert map_body["items"][0]["public_lng"] == 76.967

    map_filtered = client.get("/api/v1/public/map?category_code=water_supply")
    assert map_filtered.status_code == 200
    assert map_filtered.json()["total"] == 1
    assert map_filtered.json()["items"][0]["category_code"] == "water_supply"

    # 3. /public/issues (pagination, filters, anonymised verification & community-only stats)
    list_res = client.get("/api/v1/public/issues?limit=10&offset=0&department_code=SIM-CBE-ROADS")
    assert list_res.status_code == 200, list_res.text
    list_body = list_res.json()
    _assert_zero_pii(list_body, raw_text=list_res.text)
    assert list_body["total"] == 1
    item = list_body["items"][0]
    assert item["reference_code"] == "JS-CBE-2026-990001"
    assert item["verification_outcome"] == "approved"
    # Community stats must EXCLUDE the reporter's rating=1 / dissatisfied row
    assert item["community_feedback"] == {
        "total_count": 1,
        "average_rating": 5.0,
        "satisfied_count": 1,
        "dissatisfied_count": 0,
    }

    # 4. /public/issues/{id} — public returns 200 with timeline dates only; private returns 404
    det_res = client.get(f"/api/v1/public/issues/{pub_res_id}")
    assert det_res.status_code == 200, det_res.text
    det_body = det_res.json()
    _assert_zero_pii(det_body, raw_text=det_res.text)
    assert len(det_body["public_timeline"]) == 1
    assert det_body["public_timeline"][0]["to_status"] == "resolved"
    assert client.get(f"/api/v1/public/issues/{priv_id}").status_code == 404
    assert client.get(f"/api/v1/public/issues/{uuid.uuid4()}").status_code == 404

    # 5. /public/departments/summary — real volume & avg_resolution_hours (~24h for Roads)
    dept_res = client.get("/api/v1/public/departments/summary")
    assert dept_res.status_code == 200, dept_res.text
    dept_body = dept_res.json()
    _assert_zero_pii(dept_body, raw_text=dept_res.text)
    roads = next(d for d in dept_body["items"] if d["department_code"] == "SIM-CBE-ROADS")
    assert roads["total_issues"] == 1
    assert roads["resolved_or_closed_issues"] == 1
    assert roads["avg_resolution_hours"] is not None
    assert 23.0 <= roads["avg_resolution_hours"] <= 25.0

    # 6. Existing /public/projects remains healthy and zero-PII
    proj_res = client.get("/api/v1/public/projects")
    assert proj_res.status_code == 200
    _assert_zero_pii(proj_res.json(), raw_text=proj_res.text, allow_project_description=True)


def test_public_transparency_negative_inputs_and_edge_cases(client) -> None:
    session = get_session_factory()()
    try:
        # Seed a public unassigned issue and a public disputed issue (both is_public=True per spec)
        now = datetime.now(timezone.utc)
        for ref_code, st, dept_id in (
            ("JS-CBE-2026-991001", "submitted", None),
            ("JS-CBE-2026-991002", "disputed", uuid.UUID(DEPT_ROADS)),
            ("JS-CBE-2026-991003", "submitted", uuid.UUID(DEPT_ROADS)),  # private!
        ):
            iss = CivicIssue(
                reference_code=ref_code,
                reporter_id=uuid.UUID(DEMO_CITIZEN_ID),
                category_id=uuid.UUID(CAT_ROADS),
                region_id=uuid.UUID(REGION_W01),
                current_department_id=dept_id,
                title=SECRET_TITLE,
                description=SECRET_DESC,
                status=st,
                priority_level="medium",
                priority_score=40.0,
                priority_breakdown={"formula_version": "v2"},
                safety_hazard_flag=False,
                is_public=(ref_code != "JS-CBE-2026-991003"),
                is_demo_data=True,
                submitted_at=now,
            )
            session.add(iss)
            session.flush()
            session.add(
                IssueLocation(
                    issue_id=iss.id,
                    latitude=11.016842,
                    longitude=76.967418,
                    public_lat=11.017,
                    public_lng=76.967,
                    address_text=SECRET_ADDRESS,
                    location_source="map_pin",
                )
            )
        session.commit()
    finally:
        session.close()

    # Public unassigned & disputed issues obey is_public=True with zero PII
    list_res = client.get("/api/v1/public/issues")
    assert list_res.status_code == 200
    body = list_res.json()
    _assert_zero_pii(body, raw_text=list_res.text)
    refs = {i["reference_code"] for i in body["items"]}
    assert "JS-CBE-2026-991001" in refs
    assert "JS-CBE-2026-991002" in refs
    assert "JS-CBE-2026-991003" not in refs  # non-public strictly excluded

    # Malformed UUID -> 422 structured envelope, no traceback
    bad_uuid = client.get("/api/v1/public/issues/not-a-valid-uuid")
    assert bad_uuid.status_code == 422
    assert "error" in bad_uuid.json()
    assert "Traceback" not in bad_uuid.text

    # Invalid pagination & enum filter bounds
    assert client.get("/api/v1/public/issues?limit=0").status_code == 422
    assert client.get("/api/v1/public/issues?limit=101").status_code == 422
    assert client.get("/api/v1/public/issues?offset=-1").status_code == 422
    assert client.get("/api/v1/public/issues?status=invented_status").status_code == 422
    assert client.get("/api/v1/public/map?limit=501").status_code == 422
    assert client.get("/api/v1/public/map?limit=0").status_code == 422

    # SQL-injection-like filter strings are safely parameterized and yield 0 rows
    for payload in ("' OR '1'='1", "roads; DROP TABLE civic_issues;--"):
        inj_res = client.get("/api/v1/public/issues", params={"category_code": payload})
        assert inj_res.status_code == 200
        assert inj_res.json()["total"] == 0
        map_inj = client.get("/api/v1/public/map", params={"region_code": payload})
        assert map_inj.status_code == 200
        assert map_inj.json()["total"] == 0

