"""Day 2 Task 2: Comprehensive tests for shared `ai_safety`, `llm_provider.generate_json`,
`complaint_analyzer` schemas, and `complaint_analyzer_service`.

All external Gemini calls are intercepted offline via `httpx.MockTransport` — zero live
network requests and zero real API keys required.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.database import get_session_factory
from app.models.entities import (
    AdministrativeRegion,
    AuditLog,
    CivicIssue,
    IssueCategory,
    IssueLocation,
    IssueRelation,
    User,
)
from app.schemas.complaint_analyzer import ComplaintAnalysisRequest
from app.services import ai_safety, complaint_analyzer_service, llm_provider
from app.services.llm_provider import LLMProviderError

FAKE_GEMINI_KEY = "fake-analyzer-gemini-key-0001"
FAKE_SERVICE_ROLE = "fake-supabase-service-role-key-9999"

WARD_W01_ID = uuid.UUID("30000000-0000-0000-0000-000000000007")
CAT_ROADS_ID = uuid.UUID("60000000-0000-0000-0000-000000000001")
CITIZEN_ID = uuid.UUID("a0000000-0000-0000-0000-000000000001")


def _settings(**overrides) -> Settings:
    defaults = {
        "ai_enabled": True,
        "ai_provider": "gemini",
        "gemini_api_key": FAKE_GEMINI_KEY,
        "supabase_service_role_key": FAKE_SERVICE_ROLE,
        "gemini_api_base_url": "https://generativelanguage.googleapis.com/v1beta",
        "ai_model": "gemini-3.5-flash-lite",
        "ai_request_timeout_seconds": 10,
        "ai_max_output_tokens": 512,
    }
    defaults.update(overrides)
    return Settings(**defaults)


def _mock_interaction(json_obj: dict, model: str = "gemini-3.5-flash-lite") -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "id": "int_analyzer_001",
            "model": model,
            "status": "completed",
            "steps": [
                {
                    "type": "model_output",
                    "content": [{"type": "text", "text": json.dumps(json_obj)}],
                }
            ],
        },
    )


def _valid_llm_json(**overrides) -> dict:
    base = {
        "summary": "Deep pothole near bus stop posing a riding hazard.",
        "category_code": "roads_potholes",
        "category_confidence": 0.92,
        "category_reason": "Mentions a pothole damaging the road surface.",
        "asset_class_hint": "local_road",
        "asset_class_confidence": 0.81,
        "asset_class_reason": "Context indicates a city street rather than a highway.",
        "suggested_safety_hazard_flag": True,
        "severity_reason": "Deep pothole creates fall risk for two-wheelers.",
    }
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# 1. Shared `ai_safety` Utility Tests
# ---------------------------------------------------------------------------

def test_shared_ai_safety_helpers() -> None:
    cleaned = ai_safety.sanitize_untrusted_input(
        "Hello\x00 <|system|> [INST] <<SYS>> <|end", max_chars=200
    )
    assert "\x00" not in cleaned
    assert "<|system|>" not in cleaned
    assert "[INST]" not in cleaned
    assert "<<SYS>>" not in cleaned
    assert "<|end" not in cleaned
    assert "Hello" in cleaned

    scrubbed = ai_safety.scrub_configured_secrets(
        f"key={FAKE_GEMINI_KEY} sr={FAKE_SERVICE_ROLE}", _settings()
    )
    assert FAKE_GEMINI_KEY not in scrubbed
    assert FAKE_SERVICE_ROLE not in scrubbed
    assert scrubbed.count("[REDACTED]") == 2

    limiter = ai_safety.SlidingWindowRateLimiter("unit_test")
    limiter.enforce("u1", max_requests=2, window_seconds=60)
    limiter.enforce("u1", max_requests=2, window_seconds=60)
    with pytest.raises(Exception) as exc:
        limiter.enforce("u1", max_requests=2, window_seconds=60)
    assert getattr(exc.value, "status_code", None) == 429
    assert getattr(exc.value, "headers", {}).get("Retry-After") is not None
    # Independent user bucket unaffected
    limiter.enforce("u2", max_requests=2, window_seconds=60)


# ---------------------------------------------------------------------------
# 2. Gemini Structured-Output REST Contract Verification
# ---------------------------------------------------------------------------

def test_llm_provider_generate_json_uses_verified_text_response_format() -> None:
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["headers"] = dict(request.headers)
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return _mock_interaction(_valid_llm_json())

    with httpx.Client(transport=httpx.MockTransport(handler)) as mock_client:
        res = llm_provider.generate_json(
            prompt="Analyze this complaint",
            json_schema=complaint_analyzer_service.GEMINI_ANALYSIS_JSON_SCHEMA,
            system_instruction="Return JSON only.",
            settings=_settings(),
            client=mock_client,
        )

    body = captured["body"]
    assert captured["url"] == "https://generativelanguage.googleapis.com/v1beta/interactions"
    assert captured["headers"].get("x-goog-api-key") == FAKE_GEMINI_KEY
    assert "response_mime_type" not in body
    assert body["store"] is False
    assert body["response_format"]["type"] == "text"
    assert body["response_format"]["mime_type"] == "application/json"
    assert body["response_format"]["schema"]["type"] == "object"
    assert res.data["category_code"] == "roads_potholes"


# ---------------------------------------------------------------------------
# 3. Strict Request Validation Tests
# ---------------------------------------------------------------------------

def test_request_schema_validation_strictness() -> None:
    # Missing description / too short / too long
    with pytest.raises(ValidationError):
        ComplaintAnalysisRequest(description="too short")
    with pytest.raises(ValidationError):
        ComplaintAnalysisRequest(description="x" * 3001)
    with pytest.raises(ValidationError):
        ComplaintAnalysisRequest(description="Valid long description text here", language="fr")  # type: ignore[arg-type]
    # Unpaired coordinates rejected
    with pytest.raises(ValidationError):
        ComplaintAnalysisRequest(description="Valid long description text here", latitude=11.0168)
    with pytest.raises(ValidationError):
        ComplaintAnalysisRequest(description="Valid long description text here", longitude=76.9674)
    # Invalid asset hint rejected
    with pytest.raises(ValidationError):
        ComplaintAnalysisRequest(
            description="Valid long description text here",
            selected_asset_class_hint="helicopter_pad",  # type: ignore[arg-type]
        )
    # Extra injected fields rejected
    with pytest.raises(ValidationError):
        ComplaintAnalysisRequest(
            description="Valid long description text here",
            reporter_id="00000000-0000-0000-0000-000000000001",  # type: ignore[call-arg]
        )
    with pytest.raises(ValidationError):
        ComplaintAnalysisRequest(
            description="Valid long description text here",
            subcategory="fake_sub",  # type: ignore[call-arg]
        )


# ---------------------------------------------------------------------------
# 4. All 8 Canonical Category Mappings & Fallback
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("description", "expected_code"),
    [
        ("Large pothole damaging the asphalt road surface near our lane.", "roads_potholes"),
        ("Sewage drain overflow and clogged manhole causing foul smell.", "drainage_sewage"),
        ("Drinking water pipeline leak causing low water pressure today.", "water_supply"),
        ("Three streetlight lamps are not working and the street is dark.", "streetlights"),
        ("Garbage waste dumping overflowing from dustbin on the corner.", "waste_management"),
        ("Public toilet and park bench need urgent facility maintenance.", "public_facilities"),
        ("Fallen tree branch created a blocked road obstruction today.", "blocked_roads"),
        ("General public civic disruption requiring signage maintenance.", "civic_disruptions"),
    ],
)
def test_all_eight_categories_mapped_deterministically(
    test_env: Path, description: str, expected_code: str
) -> None:
    session = get_session_factory()()
    try:
        req = ComplaintAnalysisRequest(description=description, language="en")
        res = complaint_analyzer_service.analyze_complaint(
            session, req, settings=_settings(gemini_api_key="")
        )
        assert res.source_mode == "rule_based_fallback"
        assert res.fallback_reason == "AI_NOT_CONFIGURED"
        assert res.model is None
        assert res.is_advisory is True
        assert res.read_only is True
        assert res.recommended_category.category_code == expected_code
        assert "subcategory" not in res.model_dump()
    finally:
        session.close()


# ---------------------------------------------------------------------------
# 5. All 9 Asset Hints, Invalid LLM Outputs & Priority Delegation
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "asset_hint",
    list(complaint_analyzer_service.CANONICAL_ASSET_CLASSES),
)
def test_all_nine_asset_class_hints_accepted_from_llm(test_env: Path, asset_hint: str) -> None:
    session = get_session_factory()()
    try:
        req = ComplaintAnalysisRequest(
            description="Deep pothole near the junction affecting commuters every morning.",
            region_id=WARD_W01_ID,
            language="en",
        )
        with httpx.Client(
            transport=httpx.MockTransport(
                lambda _r: _mock_interaction(_valid_llm_json(asset_class_hint=asset_hint))
            )
        ) as mock_client:
            res = complaint_analyzer_service.analyze_complaint(
                session, req, settings=_settings(), client=mock_client
            )
        assert res.source_mode == "llm"
        assert res.recommended_asset_class.asset_class_hint == asset_hint
        assert res.recommended_asset_class.is_routing_hint is True
    finally:
        session.close()


def test_invalid_category_asset_hint_and_malformed_json_fall_back_safely(test_env: Path) -> None:
    session = get_session_factory()()
    try:
        req = ComplaintAnalysisRequest(
            description="Large pothole on the main street causing risk to bikes.",
            language="en",
        )
        # Unknown category code -> AI_INVALID_CATEGORY
        with httpx.Client(
            transport=httpx.MockTransport(
                lambda _r: _mock_interaction(_valid_llm_json(category_code="invented_cat"))
            )
        ) as c1:
            r1 = complaint_analyzer_service.analyze_complaint(session, req, settings=_settings(), client=c1)
        assert r1.source_mode == "rule_based_fallback"
        assert r1.fallback_reason == "AI_INVALID_CATEGORY"
        assert r1.recommended_category.category_code == "roads_potholes"

        # Unknown asset class -> AI_INVALID_ASSET_HINT
        with httpx.Client(
            transport=httpx.MockTransport(
                lambda _r: _mock_interaction(_valid_llm_json(asset_class_hint="bridge_deck"))
            )
        ) as c2:
            r2 = complaint_analyzer_service.analyze_complaint(session, req, settings=_settings(), client=c2)
        assert r2.source_mode == "rule_based_fallback"
        assert r2.fallback_reason == "AI_INVALID_ASSET_HINT"

        # Malformed JSON text -> AI_INVALID_RESPONSE
        bad_json_resp = httpx.Response(
            200,
            json={
                "id": "bad",
                "status": "completed",
                "steps": [{"type": "model_output", "content": [{"type": "text", "text": "{not json"}]}],
            },
        )
        with httpx.Client(transport=httpx.MockTransport(lambda _r: bad_json_resp)) as c3:
            r3 = complaint_analyzer_service.analyze_complaint(session, req, settings=_settings(), client=c3)
        assert r3.source_mode == "rule_based_fallback"
        assert r3.fallback_reason == "AI_INVALID_RESPONSE"
    finally:
        session.close()


def test_priority_delegated_to_v2_and_routing_reused_and_missing_region(test_env: Path) -> None:
    session = get_session_factory()()
    try:
        # Even if LLM attempts to inject priority_score=999, backend uses v2 formula:
        # roads_potholes base_severity=3 -> 3*15=45 + safety_hazard(25) = 70 (high)
        req_with_region = ComplaintAnalysisRequest(
            description="Deep pothole on local residential street posing accident risk.",
            region_id=WARD_W01_ID,
            language="en",
        )
        with httpx.Client(
            transport=httpx.MockTransport(
                lambda _r: _mock_interaction(
                    _valid_llm_json(
                        category_code="roads_potholes",
                        asset_class_hint="local_road",
                        suggested_safety_hazard_flag=True,
                        priority_score=999,
                    )
                )
            )
        ) as mock_client:
            res = complaint_analyzer_service.analyze_complaint(
                session, req_with_region, settings=_settings(), client=mock_client
            )

        assert res.priority_recommendation.formula_version == "v2"
        assert res.priority_recommendation.priority_score == 70.0
        assert res.priority_recommendation.priority_level == "high"
        assert res.priority_recommendation.breakdown["linked_duplicate_count"] == 0
        assert res.priority_recommendation.breakdown["age_days"] == 0.0

        assert res.department_recommendation.evaluated is True
        assert res.department_recommendation.match_type == "exact_asset"
        assert "Roads" in (res.department_recommendation.department_name or "")

        # Missing region -> explicit not_evaluated
        req_no_region = ComplaintAnalysisRequest(
            description="Deep pothole on local residential street posing accident risk.",
            language="en",
        )
        res_no_reg = complaint_analyzer_service.analyze_complaint(
            session, req_no_region, settings=_settings(gemini_api_key="")
        )
        assert res_no_reg.department_recommendation.evaluated is False
        assert res_no_reg.department_recommendation.match_type == "not_evaluated"
    finally:
        session.close()


# ---------------------------------------------------------------------------
# 6. Missing Info, Duplicate Privacy, PII Exclusion, Secrets & No DB Writes
# ---------------------------------------------------------------------------

def test_missing_information_and_tamil_fallback(test_env: Path) -> None:
    session = get_session_factory()()
    try:
        sparse_en = ComplaintAnalysisRequest(description="Broken lamp outside gate area.", language="en")
        res_sparse = complaint_analyzer_service.analyze_complaint(
            session, sparse_en, settings=_settings(gemini_api_key="")
        )
        fields = {item.field for item in res_sparse.missing_information}
        assert fields == {
            "exact_location",
            "nearby_landmark",
            "issue_duration",
            "damage_extent",
            "recurring_nature",
            "evidence_photo",
        }
        assert all(item.is_optional for item in res_sparse.missing_information)
        assert res_sparse.duplicate_warning.evaluated is False

        # Providing full details clears all 6 missing-info prompts
        rich_en = ComplaintAnalysisRequest(
            title="Repeated large pothole near school",
            description="A large deep pothole has been there for 5 days and keeps recurring every monsoon near the school.",
            latitude=11.0168,
            longitude=76.9674,
            landmark_text="Gandhipuram bus stop",
            has_photo=True,
            language="en",
        )
        res_rich = complaint_analyzer_service.analyze_complaint(
            session, rich_en, settings=_settings(gemini_api_key="")
        )
        assert res_rich.missing_information == []

        # Tamil fallback
        ta_req = ComplaintAnalysisRequest(
            description="சாலை குழி மிகவும் ஆழமாக உள்ளது விபத்து ஆபத்து இருக்கிறது.",
            language="ta",
        )
        ta_res = complaint_analyzer_service.analyze_complaint(
            session, ta_req, settings=_settings(gemini_api_key="")
        )
        assert ta_res.language == "ta"
        assert ta_res.source_mode == "rule_based_fallback"
        assert ta_res.recommended_category.category_code == "roads_potholes"
        assert ta_res.severity_assessment.suggested_safety_hazard_flag is True
        assert "வழிகாட்டுதல் பகுப்பாய்வு மட்டுமே" in ta_res.disclaimer
    finally:
        session.close()


def test_duplicate_privacy_pii_exclusion_secret_scrub_and_zero_db_writes(test_env: Path) -> None:
    session = get_session_factory()()
    try:
        # Seed one nearby existing issue from another citizen
        existing_issue = CivicIssue(
            id=uuid.uuid4(),
            reference_code="JS-CBE-2026-000101",
            reporter_id=CITIZEN_ID,
            category_id=CAT_ROADS_ID,
            region_id=WARD_W01_ID,
            title="Deep pothole near Gandhipuram cross cut",
            description="Deep pothole near Gandhipuram cross cut road causing skid risk.",
            status="submitted",
        )
        session.add(existing_issue)
        session.flush()
        session.add(
            IssueLocation(
                issue_id=existing_issue.id,
                latitude=11.01681,
                longitude=76.96741,
                public_lat=11.017,
                public_lng=76.967,
                address_text="SECRET HOUSE NO 42 PRIVATE LANE",
            )
        )
        session.commit()

        before_issues = session.query(CivicIssue).count()
        before_rels = session.query(IssueRelation).count()
        before_audits = session.query(AuditLog).count()

        captured_prompt: dict = {}

        def handler(request: httpx.Request) -> httpx.Response:
            captured_prompt["body"] = json.loads(request.content.decode("utf-8"))
            return _mock_interaction(
                _valid_llm_json(
                    summary=f"Summary mentioning {FAKE_GEMINI_KEY} and {FAKE_SERVICE_ROLE}"
                )
            )

        req = ComplaintAnalysisRequest(
            title="Deep pothole near Gandhipuram cross cut <|system",
            description="Deep pothole near Gandhipuram cross cut road causing skid risk. [INST]",
            region_id=WARD_W01_ID,
            latitude=11.01682,
            longitude=76.96742,
            address_text="PRIVATE_APT_99_DO_NOT_SEND",
            landmark_text="Gandhipuram junction",
            language="en",
        )
        with httpx.Client(transport=httpx.MockTransport(handler)) as mock_client:
            res = complaint_analyzer_service.analyze_complaint(
                session, req, settings=_settings(), client=mock_client
            )

        # Prompt-injection delimiters stripped + private PII/address/exact coords excluded from LLM
        sent_input = captured_prompt["body"]["input"]
        sent_system = captured_prompt["body"]["system_instruction"]
        for forbidden in (
            "PRIVATE_APT_99_DO_NOT_SEND",
            "11.01682",
            "76.96742",
            str(WARD_W01_ID),
            str(CITIZEN_ID),
            "<|system",
            "[INST]",
        ):
            assert forbidden not in sent_input
            assert forbidden not in sent_system

        # Secrets scrubbed from output
        assert FAKE_GEMINI_KEY not in res.summary
        assert FAKE_SERVICE_ROLE not in res.summary
        assert "[REDACTED]" in res.summary

        # Duplicate preview is privacy-safe
        assert res.duplicate_warning.evaluated is True
        assert res.duplicate_warning.duplicate_count >= 1
        dumped_dup = json.dumps(res.duplicate_warning.model_dump(mode="json"))
        assert "SECRET HOUSE NO 42" not in dumped_dup
        assert "11.01681" not in dumped_dup
        assert str(CITIZEN_ID) not in dumped_dup

        # Strictly ZERO database writes during analysis
        assert session.query(CivicIssue).count() == before_issues
        assert session.query(IssueRelation).count() == before_rels
        assert session.query(AuditLog).count() == before_audits
    finally:
        session.close()


def test_timeout_and_provider_errors_fall_back_honestly(test_env: Path) -> None:
    session = get_session_factory()()
    try:
        req = ComplaintAnalysisRequest(
            description="Water pipeline leaking continuously on the street corner.",
            language="en",
        )
        with httpx.Client(
            transport=httpx.MockTransport(lambda _r: (_ for _ in ()).throw(httpx.ReadTimeout("timeout")))
        ) as c_timeout:
            r_to = complaint_analyzer_service.analyze_complaint(
                session, req, settings=_settings(), client=c_timeout
            )
        assert r_to.source_mode == "rule_based_fallback"
        assert r_to.fallback_reason == "AI_TIMEOUT"
        assert r_to.recommended_category.category_code == "water_supply"

        with httpx.Client(
            transport=httpx.MockTransport(lambda _r: httpx.Response(429, text="rate limited"))
        ) as c_429:
            r_429 = complaint_analyzer_service.analyze_complaint(
                session, req, settings=_settings(), client=c_429
            )
        assert r_429.source_mode == "rule_based_fallback"
        assert r_429.fallback_reason == "AI_RATE_LIMITED"
    finally:
        session.close()
