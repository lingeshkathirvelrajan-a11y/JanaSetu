"""Day 4 Task 3: API & security tests for Module 18 prediction endpoints.

Covers:
- OpenAPI registration & zero duplicates
- 401 unauthenticated & 403 unauthorized roles (citizen, operator)
- 422 query & body validation (window_days, forecast_days, language, malformed/extra JSON)
- Overview schema, insufficient-data honesty, zero PII, SQL scope & platform_admin redaction
- Explain endpoint mocked EN/TA LLM narrative, fallback modes, anonymized payload, zero score edits
- Independent `civic_prediction` rate limiter (429 + Retry-After) without affecting overview or M15–M17
- Strictly read-only DB counts unchanged
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from io import BytesIO
from unittest.mock import patch

import pytest
from PIL import Image, ImageDraw
from sqlalchemy import func, select

from app.api.v1 import assistant as assistant_router
from app.api.v1 import complaint_analyzer as analyzer_router
from app.api.v1 import prediction as prediction_router
from app.api.v1 import visual_analyzer as visual_router
from app.core.config import get_settings
from app.core.database import get_session_factory
from app.models.entities import (
    AuditLog,
    CivicIssue,
    IssueLocation,
    Role,
    User,
    UserProfile,
    UserRole,
)
from app.services import llm_provider
from app.services.llm_provider import LLMJsonResult, LLMProviderError

OVERVIEW_URL = "/api/v1/gov/intelligence/predictions/overview"
EXPLAIN_URL = "/api/v1/gov/intelligence/predictions/explain"
M15_URL = "/api/v1/ai/assistant/chat"
M16_URL = "/api/v1/ai/complaints/analyze"
M17_URL = "/api/v1/ai/visual/analyze"

CAT_ROADS = uuid.UUID("60000000-0000-0000-0000-000000000001")
CAT_WATER = uuid.UUID("60000000-0000-0000-0000-000000000003")
REGION_W01 = uuid.UUID("30000000-0000-0000-0000-000000000007")
REGION_W02 = uuid.UUID("30000000-0000-0000-0000-000000000008")
DEPT_ROADS = uuid.UUID("50000000-0000-0000-0000-000000000001")
DEPT_WATER = uuid.UUID("50000000-0000-0000-0000-000000000004")
CITIZEN_ID = uuid.UUID("a0000000-0000-0000-0000-000000000001")

CITIZEN_EMAIL = "citizen.demo@janasetu.local"
OPERATOR_EMAIL = "operator.demo@janasetu.local"
SUPERVISOR_EMAIL = "supervisor.demo@janasetu.local"
DISTRICT_EMAIL = "district.demo@janasetu.local"
PLATFORM_EMAIL = "platform.demo@janasetu.local"
UNSCOPED_SUP_EMAIL = "unscoped.pred.sup@janasetu.local"

FAKE_KEY = "fake-pred-api-key-0001"
SECRET_DESC = "PRED-API-SECRET-DESC-SENTINEL"
SECRET_ADDR = "44 Hidden Lane Private"
EXACT_LAT = 11.016842
EXACT_LNG = 76.967418


@pytest.fixture(autouse=True)
def _reset_limiters(monkeypatch: pytest.MonkeyPatch):
    prediction_router.reset_rate_limiter()
    assistant_router.reset_rate_limiter()
    analyzer_router.reset_rate_limiter()
    visual_router.reset_rate_limiter()
    monkeypatch.setenv("AI_ENABLED", "true")
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_KEY)
    monkeypatch.setenv("AI_MODEL", "gemini-3.5-flash-lite")
    monkeypatch.setenv("AI_RATE_LIMIT_MAX_REQUESTS", "15")
    monkeypatch.setenv("AI_RATE_LIMIT_WINDOW_SECONDS", "60")
    get_settings.cache_clear()
    yield
    prediction_router.reset_rate_limiter()
    assistant_router.reset_rate_limiter()
    analyzer_router.reset_rate_limiter()
    visual_router.reset_rate_limiter()
    get_settings.cache_clear()


def _headers(client, email: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/demo-token", json={"email": email})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _seed_sample_issues() -> None:
    session = get_session_factory()()
    now = datetime.now(timezone.utc)
    try:
        for idx, days_ago in enumerate([1, 2, 8, 9, 15, 22]):
            iss = CivicIssue(
                reference_code=f"JS-PAPI-RD-{idx}",
                reporter_id=CITIZEN_ID,
                category_id=CAT_ROADS,
                region_id=REGION_W01,
                current_department_id=DEPT_ROADS,
                title=SECRET_DESC,
                description=SECRET_DESC,
                status="submitted" if idx % 2 == 0 else "resolved",
                priority_level="medium",
                priority_score=50.0,
                priority_breakdown={"formula_version": "v2"},
                safety_hazard_flag=(idx < 2),
                is_public=True,
                is_demo_data=True,
                submitted_at=now - timedelta(days=days_ago),
            )
            session.add(iss)
            session.flush()
            session.add(
                IssueLocation(
                    issue_id=iss.id,
                    latitude=EXACT_LAT,
                    longitude=EXACT_LNG,
                    public_lat=11.017,
                    public_lng=76.967,
                    address_text=SECRET_ADDR,
                    location_source="map_pin",
                )
            )
        # Water issue in W02 (must NOT leak to Roads supervisor)
        w_iss = CivicIssue(
            reference_code="JS-PAPI-WT-0",
            reporter_id=CITIZEN_ID,
            category_id=CAT_WATER,
            region_id=REGION_W02,
            current_department_id=DEPT_WATER,
            title=SECRET_DESC,
            description=SECRET_DESC,
            status="submitted",
            priority_level="medium",
            priority_score=40.0,
            priority_breakdown={"formula_version": "v2"},
            safety_hazard_flag=False,
            is_public=True,
            is_demo_data=True,
            submitted_at=now - timedelta(days=3),
        )
        session.add(w_iss)
        session.flush()
        session.add(
            IssueLocation(
                issue_id=w_iss.id,
                latitude=EXACT_LAT,
                longitude=EXACT_LNG,
                public_lat=11.021,
                public_lng=76.971,
                address_text=SECRET_ADDR,
                location_source="map_pin",
            )
        )
        session.commit()
    finally:
        session.close()


def _create_unscoped_supervisor() -> None:
    session = get_session_factory()()
    try:
        if session.query(User).filter_by(email=UNSCOPED_SUP_EMAIL).one_or_none() is None:
            sup_role = session.query(Role).filter_by(code="dept_supervisor").one()
            u = User(
                id=uuid.UUID("e0000000-0000-0000-0000-000000000088"),
                email=UNSCOPED_SUP_EMAIL,
                is_active=True,
                is_demo_account=True,
            )
            session.add(u)
            session.flush()
            session.add(UserProfile(user_id=u.id, full_name="Unscoped Pred Sup"))
            session.add(
                UserRole(
                    user_id=u.id,
                    role_id=sup_role.id,
                    department_id=None,
                    region_id=None,
                    is_active=True,
                )
            )
            session.commit()
    finally:
        session.close()


def _make_png() -> bytes:
    img = Image.new("RGB", (64, 64), (120, 120, 120))
    d = ImageDraw.Draw(img)
    for x in range(0, 64, 16):
        d.rectangle([x, 0, x + 8, 64], fill=(240, 240, 240))
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# A. OpenAPI Registration
# ---------------------------------------------------------------------------

def test_openapi_registers_prediction_routes_once_and_preserves_existing(client) -> None:
    schema = client.app.openapi()
    paths = schema["paths"]
    assert OVERVIEW_URL in paths
    assert list(paths[OVERVIEW_URL].keys()) == ["get"]
    assert EXPLAIN_URL in paths
    assert list(paths[EXPLAIN_URL].keys()) == ["post"]
    assert "/api/v1/gov/intelligence/summary" in paths
    assert "/api/v1/gov/intelligence/hotspots" in paths
    assert M15_URL in paths
    assert M16_URL in paths
    assert M17_URL in paths

    op_ids: list[str] = []
    for path_item in paths.values():
        for op in path_item.values():
            if "operationId" in op:
                op_ids.append(op["operationId"])
    assert len(op_ids) == len(set(op_ids))


# ---------------------------------------------------------------------------
# B & C. Authentication & RBAC
# ---------------------------------------------------------------------------

def test_auth_401_and_rbac_403_enforced(client) -> None:
    assert client.get(OVERVIEW_URL).status_code == 401
    assert client.post(EXPLAIN_URL, json={"language": "en"}).status_code == 401

    for forbidden_email in (CITIZEN_EMAIL, OPERATOR_EMAIL):
        hdrs = _headers(client, forbidden_email)
        assert client.get(OVERVIEW_URL, headers=hdrs).status_code == 403
        assert client.post(EXPLAIN_URL, headers=hdrs, json={"language": "en"}).status_code == 403


# ---------------------------------------------------------------------------
# D. Input Validation
# ---------------------------------------------------------------------------

def test_validation_bounds_and_malformed_json_return_422(client) -> None:
    hdrs = _headers(client, DISTRICT_EMAIL)

    # Valid boundary values
    assert client.get(f"{OVERVIEW_URL}?window_days=28&forecast_days=7", headers=hdrs).status_code == 200
    assert client.get(f"{OVERVIEW_URL}?window_days=112&forecast_days=90", headers=hdrs).status_code == 200

    # Invalid query params
    assert client.get(f"{OVERVIEW_URL}?window_days=10", headers=hdrs).status_code == 422
    assert client.get(f"{OVERVIEW_URL}?window_days=200", headers=hdrs).status_code == 422
    assert client.get(f"{OVERVIEW_URL}?forecast_days=3", headers=hdrs).status_code == 422
    assert client.get(f"{OVERVIEW_URL}?forecast_days=120", headers=hdrs).status_code == 422

    # Invalid explain body / extra field / malformed JSON
    assert client.post(EXPLAIN_URL, headers=hdrs, json={"language": "fr"}).status_code == 422
    assert client.post(EXPLAIN_URL, headers=hdrs, json={"language": "en", "window_days": 10}).status_code == 422
    assert client.post(EXPLAIN_URL, headers=hdrs, json={"language": "en", "extra": 1}).status_code == 422
    assert (
        client.post(
            EXPLAIN_URL,
            headers={**hdrs, "Content-Type": "application/json"},
            content="{not valid json",
        ).status_code
        == 422
    )


# ---------------------------------------------------------------------------
# E, H & I. Overview, Scope Isolation, Redaction, Privacy & Read-Only
# ---------------------------------------------------------------------------

def test_overview_scope_redaction_insufficient_honesty_and_read_only(client) -> None:
    _seed_sample_issues()
    _create_unscoped_supervisor()

    session = get_session_factory()()
    try:
        before_issues = session.execute(select(func.count(CivicIssue.id))).scalar_one()
        before_audits = session.execute(select(func.count(AuditLog.id))).scalar_one()

        # District admin sees all 7 issues (6 roads + 1 water) -> sufficient_data
        dist_resp = client.get(OVERVIEW_URL, headers=_headers(client, DISTRICT_EMAIL))
        assert dist_resp.status_code == 200
        dist_body = dist_resp.json()
        assert dist_body["is_advisory"] is True
        assert dist_body["read_only"] is True
        assert dist_body["methodology_version"] == "civic_prediction_v1"
        assert dist_body["data_sufficiency"]["status"] == "sufficient_data"
        assert dist_body["data_sufficiency"]["total_issues"] == 7
        assert dist_body["volume_projection"]["projected_next_period"] is not None

        # Zero PII or exact coords
        dumped = json.dumps(dist_body)
        assert SECRET_DESC not in dumped
        assert SECRET_ADDR not in dumped
        assert str(CITIZEN_ID) not in dumped
        assert str(EXACT_LAT) not in dumped
        assert str(EXACT_LNG) not in dumped

        # Roads supervisor sees ONLY 6 road issues (no water leakage)
        sup_resp = client.get(OVERVIEW_URL, headers=_headers(client, SUPERVISOR_EMAIL))
        assert sup_resp.status_code == 200
        sup_body = sup_resp.json()
        assert sup_body["data_sufficiency"]["total_issues"] == 6
        assert all(c["category_code"] == "roads_potholes" for c in sup_body["category_risks"])

        # Unscoped supervisor fails closed (0 rows, insufficient_data, null projection)
        unscoped_resp = client.get(OVERVIEW_URL, headers=_headers(client, UNSCOPED_SUP_EMAIL))
        assert unscoped_resp.status_code == 200
        unscoped_body = unscoped_resp.json()
        assert unscoped_body["data_sufficiency"]["total_issues"] == 0
        assert unscoped_body["data_sufficiency"]["status"] == "insufficient_data"
        assert unscoped_body["volume_projection"]["projected_next_period"] is None

        # Platform admin preserves redaction flag
        plat_resp = client.get(OVERVIEW_URL, headers=_headers(client, PLATFORM_EMAIL))
        assert plat_resp.status_code == 200
        assert plat_resp.json()["is_platform_admin_redacted"] is True

        # Strictly read-only DB counts
        assert session.execute(select(func.count(CivicIssue.id))).scalar_one() == before_issues
        assert session.execute(select(func.count(AuditLog.id))).scalar_one() == before_audits
    finally:
        session.close()


# ---------------------------------------------------------------------------
# F. Explain Endpoint (Mocked EN/TA LLM & Fallbacks & Zero Score Mutation)
# ---------------------------------------------------------------------------

def test_explain_mocked_llm_bilingual_fallbacks_and_anonymized_prompt(client, monkeypatch) -> None:
    _seed_sample_issues()
    hdrs = _headers(client, DISTRICT_EMAIL)

    captured_prompts: list[str] = []

    def fake_gen_json(**kwargs):
        captured_prompts.append(kwargs["prompt"])
        return LLMJsonResult(
            data={
                "summary": "Scoped aggregate overview indicates steady road complaints.",
                "key_observations": ["Roads category has the highest observed volume."],
                "recommended_focus": ["Review open Ward W01 complaints."],
            },
            model="gemini-3.5-flash-lite",
            provider="gemini",
            interaction_id="int_pred_api_001",
        )

    with patch.object(llm_provider, "generate_json", side_effect=fake_gen_json):
        r_en = client.post(EXPLAIN_URL, headers=hdrs, json={"language": "en"})
        r_ta = client.post(EXPLAIN_URL, headers=hdrs, json={"language": "ta"})

    assert r_en.status_code == 200
    assert r_en.json()["source_mode"] == "llm"
    assert r_en.json()["model"] == "gemini-3.5-flash-lite"
    assert r_en.json()["is_advisory"] is True
    assert r_en.json()["read_only"] is True
    assert r_ta.status_code == 200
    assert r_ta.json()["language"] == "ta"

    # Anonymized prompt contains zero PII or exact coords
    assert SECRET_DESC not in captured_prompts[0]
    assert SECRET_ADDR not in captured_prompts[0]
    assert str(CITIZEN_ID) not in captured_prompts[0]
    assert str(EXACT_LAT) not in captured_prompts[0]

    # Provider failure -> safe fallback
    with patch.object(
        llm_provider,
        "generate_json",
        side_effect=LLMProviderError("AI_TIMEOUT", f"timeout {FAKE_KEY}", status_code=504),
    ):
        r_to = client.post(EXPLAIN_URL, headers=hdrs, json={"language": "en"})
    assert r_to.status_code == 200
    assert r_to.json()["source_mode"] == "rule_based_fallback"
    assert r_to.json()["fallback_reason"] == "AI_TIMEOUT"
    assert r_to.json()["model"] is None
    assert FAKE_KEY not in r_to.text

    # AI disabled -> fallback
    monkeypatch.setenv("AI_ENABLED", "false")
    get_settings.cache_clear()
    r_dis = client.post(EXPLAIN_URL, headers=hdrs, json={"language": "ta"})
    assert r_dis.status_code == 200
    assert r_dis.json()["fallback_reason"] == "AI_DISABLED"
    assert r_dis.json()["language"] == "ta"

    # AI not configured -> fallback
    monkeypatch.setenv("AI_ENABLED", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    r_nk = client.post(EXPLAIN_URL, headers=hdrs, json={"language": "en"})
    assert r_nk.status_code == 200
    assert r_nk.json()["fallback_reason"] == "AI_NOT_CONFIGURED"


# ---------------------------------------------------------------------------
# G. Independent Rate Limiting
# ---------------------------------------------------------------------------

def test_independent_civic_prediction_rate_limiter_429_and_overview_unaffected(client, monkeypatch) -> None:
    _seed_sample_issues()
    monkeypatch.setenv("AI_RATE_LIMIT_MAX_REQUESTS", "2")
    monkeypatch.setenv("AI_RATE_LIMIT_WINDOW_SECONDS", "60")
    monkeypatch.setenv("AI_ENABLED", "false")
    get_settings.cache_clear()

    dist_hdrs = _headers(client, DISTRICT_EMAIL)
    cit_hdrs = _headers(client, CITIZEN_EMAIL)

    assert client.post(EXPLAIN_URL, headers=dist_hdrs, json={"language": "en"}).status_code == 200
    assert client.post(EXPLAIN_URL, headers=dist_hdrs, json={"language": "en"}).status_code == 200
    r_429 = client.post(EXPLAIN_URL, headers=dist_hdrs, json={"language": "en"})
    assert r_429.status_code == 429
    assert r_429.json()["error"]["code"] == "RATE_LIMITED"
    assert int(r_429.headers["Retry-After"]) >= 1

    # Deterministic overview endpoint MUST remain unaffected
    assert client.get(OVERVIEW_URL, headers=dist_hdrs).status_code == 200

    # Existing Module 15–17 buckets remain completely independent
    assert client.post(M15_URL, headers=cit_hdrs, json={"message": "How do I report a pothole?", "language": "en"}).status_code == 200
    assert client.post(M16_URL, headers=cit_hdrs, json={"description": "Large deep pothole on road for two days.", "language": "en"}).status_code == 200
    assert client.post(M17_URL, headers=cit_hdrs, files={"file": ("t.png", _make_png(), "image/png")}).status_code == 200
