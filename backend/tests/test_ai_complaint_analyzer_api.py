"""Day 2 Task 3: API tests for `POST /api/v1/ai/complaints/analyze`.

All external Gemini interactions are mocked offline — zero live API calls or
real API keys required.
"""

from __future__ import annotations

import json
import uuid

import pytest
from fastapi.testclient import TestClient

from app.api.v1 import assistant as assistant_router
from app.api.v1 import complaint_analyzer as analyzer_router
from app.core.config import get_settings
from app.core.database import get_session_factory
from app.models.entities import AuditLog, CivicIssue, IssueLocation, IssueRelation
from app.services import complaint_analyzer_service
from app.services.llm_provider import LLMJsonResult, LLMProviderError

ANALYZE_ENDPOINT = "/api/v1/ai/complaints/analyze"
ASSISTANT_ENDPOINT = "/api/v1/ai/assistant/chat"

WARD_W01_ID = "30000000-0000-0000-0000-000000000007"
CAT_ROADS_ID = "60000000-0000-0000-0000-000000000001"
CITIZEN_ID = uuid.UUID("a0000000-0000-0000-0000-000000000001")
FAKE_KEY = "fake-gemini-key-for-api-tests-0001"


@pytest.fixture(autouse=True)
def _reset_limiters(monkeypatch: pytest.MonkeyPatch):
    analyzer_router.reset_rate_limiter()
    assistant_router.reset_rate_limiter()
    monkeypatch.setenv("AI_ENABLED", "true")
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_KEY)
    monkeypatch.setenv("AI_MODEL", "gemini-3.5-flash-lite")
    monkeypatch.setenv("AI_RATE_LIMIT_MAX_REQUESTS", "15")
    monkeypatch.setenv("AI_RATE_LIMIT_WINDOW_SECONDS", "60")
    get_settings.cache_clear()
    yield
    analyzer_router.reset_rate_limiter()
    assistant_router.reset_rate_limiter()
    get_settings.cache_clear()


def _headers(client, email: str = "citizen.demo@janasetu.local") -> dict[str, str]:
    resp = client.post("/api/v1/auth/demo-token", json={"email": email})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _valid_payload(**overrides) -> dict:
    base = {
        "title": "Deep pothole near Gandhipuram bus stop",
        "description": "A deep pothole on the main lane has caused two-wheeler skids for 3 days.",
        "language": "en",
        "region_id": WARD_W01_ID,
        "latitude": 11.0168,
        "longitude": 76.9674,
        "landmark_text": "Gandhipuram bus stop",
        "address_text": "SECRET PRIVATE STREET 42",
        "has_photo": False,
        "selected_asset_class_hint": "unknown",
        "selected_safety_hazard_flag": False,
    }
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# 1. Authentication & Authorization (items 1–4)
# ---------------------------------------------------------------------------

def test_unauthenticated_and_invalid_token_rejected_401(client) -> None:
    r_missing = client.post(ANALYZE_ENDPOINT, json=_valid_payload())
    assert r_missing.status_code == 401
    assert r_missing.json()["error"]["code"] == "UNAUTHENTICATED"

    r_bad = client.post(
        ANALYZE_ENDPOINT,
        headers={"Authorization": "Bearer invalid.jwt.token"},
        json=_valid_payload(),
    )
    assert r_bad.status_code == 401


@pytest.mark.parametrize(
    "staff_email",
    [
        "operator.demo@janasetu.local",
        "supervisor.demo@janasetu.local",
        "district.demo@janasetu.local",
        "platform.demo@janasetu.local",
    ],
)
def test_roles_without_issue_create_permission_rejected_403(client, staff_email: str) -> None:
    resp = client.post(ANALYZE_ENDPOINT, headers=_headers(client, staff_email), json=_valid_payload())
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "FORBIDDEN"


def test_authorized_citizen_can_access_endpoint(client, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()

    resp = client.post(ANALYZE_ENDPOINT, headers=_headers(client), json=_valid_payload())
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["is_advisory"] is True
    assert body["read_only"] is True
    assert body["source_mode"] == "rule_based_fallback"
    assert body["recommended_category"]["category_code"] == "roads_potholes"


# ---------------------------------------------------------------------------
# 2. Request Validation (items 5–14)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "bad_body",
    [
        {},  # missing description
        {"description": "too short"},  # < 15 chars
        {"description": "   " * 10},  # whitespace only
        {"description": "x" * 3001},  # > 3000 chars
        {"description": "Valid description text for testing.", "title": "t" * 161},  # title > 160
        {"description": "Valid description text for testing.", "language": "fr"},  # invalid language
        {"description": "Valid description text for testing.", "reporter_id": str(CITIZEN_ID)},  # extra field
        {"description": "Valid description text for testing.", "subcategory": "fake"},  # extra field
        {"description": "Valid description text for testing.", "latitude": 11.0168},  # lone lat
        {"description": "Valid description text for testing.", "longitude": 76.9674},  # lone lng
        {"description": "Valid description text for testing.", "latitude": 91.0, "longitude": 76.9674},  # out of range lat
        {"description": "Valid description text for testing.", "latitude": 11.0168, "longitude": 181.0},  # out of range lng
        {"description": "Valid description text for testing.", "region_id": "not-a-uuid"},  # bad UUID
        {"description": "Valid description text for testing.", "selected_category_id": "not-a-uuid"},  # bad UUID
    ],
)
def test_invalid_request_payloads_rejected_422(client, bad_body: dict) -> None:
    resp = client.post(ANALYZE_ENDPOINT, headers=_headers(client), json=bad_body)
    assert resp.status_code == 422, bad_body
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


# ---------------------------------------------------------------------------
# 3. Service Integration & Error Safety (items 15–19)
# ---------------------------------------------------------------------------

def test_valid_request_calls_service_once_and_serializes_schema(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = 0
    real_fn = complaint_analyzer_service.analyze_complaint

    def spy(db, payload, **kwargs):
        nonlocal calls
        calls += 1
        return real_fn(db, payload, **kwargs)

    def fake_json(**_kwargs):
        return LLMJsonResult(
            data={
                "summary": "Pothole creating a riding hazard.",
                "category_code": "roads_potholes",
                "category_confidence": 0.94,
                "category_reason": "Mentions deep pothole.",
                "asset_class_hint": "local_road",
                "asset_class_confidence": 0.85,
                "asset_class_reason": "City street context.",
                "suggested_safety_hazard_flag": True,
                "severity_reason": "Two-wheeler skid risk.",
            },
            model="gemini-3.5-flash-lite",
            provider="gemini",
            interaction_id="int_api_001",
        )

    monkeypatch.setattr("app.services.complaint_analyzer_service.analyze_complaint", spy)
    monkeypatch.setattr("app.services.llm_provider.generate_json", fake_json)

    resp = client.post(ANALYZE_ENDPOINT, headers=_headers(client), json=_valid_payload())
    assert resp.status_code == 200, resp.text
    assert calls == 1

    body = resp.json()
    assert body["source_mode"] == "llm"
    assert body["model"] == "gemini-3.5-flash-lite"
    assert body["fallback_reason"] is None
    assert body["priority_recommendation"]["formula_version"] == "v2"
    assert body["priority_recommendation"]["priority_score"] == 70.0
    assert body["department_recommendation"]["evaluated"] is True
    assert body["department_recommendation"]["match_type"] == "exact_asset"


def test_provider_failure_returns_rule_based_fallback(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    def raise_unavailable(**_kwargs):
        raise LLMProviderError(
            code="AI_TIMEOUT",
            message="AI provider request timed out.",
            status_code=504,
            retryable=True,
        )

    monkeypatch.setattr("app.services.llm_provider.generate_json", raise_unavailable)
    resp = client.post(ANALYZE_ENDPOINT, headers=_headers(client), json=_valid_payload())
    assert resp.status_code == 200
    body = resp.json()
    assert body["source_mode"] == "rule_based_fallback"
    assert body["fallback_reason"] == "AI_TIMEOUT"
    assert body["model"] is None


def test_malformed_service_output_and_unexpected_exception_hide_internals(
    test_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.main import create_app

    app = create_app()
    safe_client = TestClient(app, raise_server_exceptions=False)
    headers = _headers(safe_client)

    # 1. Service returns malformed object failing response schema validation
    monkeypatch.setattr(
        "app.services.complaint_analyzer_service.analyze_complaint",
        lambda _db, _payload: {"broken": True},
    )
    r_bad = safe_client.post(ANALYZE_ENDPOINT, headers=headers, json=_valid_payload())
    assert r_bad.status_code == 500
    assert "Traceback" not in r_bad.text
    assert FAKE_KEY not in r_bad.text

    # 2. Service raises unexpected runtime error with secret inside message
    def boom(_db, _payload):
        raise RuntimeError(f"internal db secret leak {FAKE_KEY}")

    monkeypatch.setattr("app.services.complaint_analyzer_service.analyze_complaint", boom)
    r_boom = safe_client.post(ANALYZE_ENDPOINT, headers=headers, json=_valid_payload())
    assert r_boom.status_code == 500
    assert r_boom.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"
    assert "internal db secret leak" not in r_boom.text
    assert FAKE_KEY not in r_boom.text


# ---------------------------------------------------------------------------
# 4. Read-Only & Privacy Guarantees (items 20–25)
# ---------------------------------------------------------------------------

def test_endpoint_is_strictly_read_only_and_privacy_safe(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()

    create_called = False

    def fail_if_created(*_args, **_kwargs):
        nonlocal create_called
        create_called = True
        raise AssertionError("Analyzer must NEVER call create_citizen_issue")

    monkeypatch.setattr("app.services.issue_service.create_citizen_issue", fail_if_created)

    session = get_session_factory()()
    try:
        existing = CivicIssue(
            id=uuid.uuid4(),
            reference_code="JS-CBE-2026-000777",
            reporter_id=CITIZEN_ID,
            category_id=uuid.UUID(CAT_ROADS_ID),
            region_id=uuid.UUID(WARD_W01_ID),
            title="Deep pothole near Gandhipuram bus stop",
            description="Deep pothole on main lane causing two-wheeler skid risk.",
            status="submitted",
        )
        session.add(existing)
        session.flush()
        session.add(
            IssueLocation(
                issue_id=existing.id,
                latitude=11.01683,
                longitude=76.96743,
                public_lat=11.017,
                public_lng=76.967,
                address_text="OTHER_CITIZEN_HOME_ADDRESS_88",
            )
        )
        session.commit()

        before_issues = session.query(CivicIssue).count()
        before_rels = session.query(IssueRelation).count()
        before_audits = session.query(AuditLog).count()

        resp = client.post(
            ANALYZE_ENDPOINT,
            headers=_headers(client),
            json=_valid_payload(address_text="CALLER_PRIVATE_ADDRESS_99"),
        )
        assert resp.status_code == 200, resp.text
        raw_text = resp.text

        # Never calls issue creation & zero DB writes
        assert create_called is False
        assert session.query(CivicIssue).count() == before_issues
        assert session.query(IssueRelation).count() == before_rels
        assert session.query(AuditLog).count() == before_audits

        # Never leaks private addresses, reporter identity, tokens, exact coords, or internal notes
        for forbidden in (
            "CALLER_PRIVATE_ADDRESS_99",
            "OTHER_CITIZEN_HOME_ADDRESS_88",
            "11.01683",
            "76.96743",
            str(CITIZEN_ID),
            "citizen.demo@janasetu.local",
            FAKE_KEY,
            "notes",
        ):
            assert forbidden not in raw_text

        body = resp.json()
        assert body["duplicate_warning"]["evaluated"] is True
        assert body["duplicate_warning"]["duplicate_count"] >= 1
        assert body["duplicate_warning"]["candidates"][0]["public_lat"] == 11.017
        assert body["duplicate_warning"]["candidates"][0]["public_lng"] == 76.967
    finally:
        session.close()


# ---------------------------------------------------------------------------
# 5. Independent Rate Limiting (items 26–30)
# ---------------------------------------------------------------------------

def test_analyzer_rate_limit_independent_from_module_15_with_retry_after(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("AI_RATE_LIMIT_MAX_REQUESTS", "2")
    monkeypatch.setenv("AI_RATE_LIMIT_WINDOW_SECONDS", "60")
    get_settings.cache_clear()

    headers = _headers(client)

    assert client.post(ANALYZE_ENDPOINT, headers=headers, json=_valid_payload()).status_code == 200
    assert client.post(ANALYZE_ENDPOINT, headers=headers, json=_valid_payload()).status_code == 200

    limited = client.post(ANALYZE_ENDPOINT, headers=headers, json=_valid_payload())
    assert limited.status_code == 429
    assert "retry-after" in {k.lower() for k in limited.headers.keys()}
    err = limited.json()["error"]
    assert err["code"] == "RATE_LIMITED"
    assert int(limited.headers["Retry-After"]) == err["details"]["retry_after_seconds"]
    assert "_analyzer_limiter" not in limited.text
    assert "SlidingWindowRateLimiter" not in limited.text

    # Module 15 assistant endpoint remains unaffected (independent limiter bucket)
    assistant_ok = client.post(
        ASSISTANT_ENDPOINT,
        headers=headers,
        json={"message": "How do I report a pothole?", "language": "en"},
    )
    assert assistant_ok.status_code == 200

    # Resetting analyzer limiter immediately restores access
    analyzer_router.reset_rate_limiter()
    assert client.post(ANALYZE_ENDPOINT, headers=headers, json=_valid_payload()).status_code == 200
