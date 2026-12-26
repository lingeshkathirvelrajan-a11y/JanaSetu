"""Day 4 Task 2: Comprehensive tests for Module 18 prediction schemas and service.

All Gemini narrative tests are mocked offline via `httpx.MockTransport` — zero live
API calls, zero real API keys, and zero database writes.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy import func, select

from app.core.config import Settings
from app.core.database import get_session_factory
from app.core.security import AuthContext
from app.models.entities import (
    AuditLog,
    CivicIssue,
    Dispute,
    InfrastructureAsset,
    IssueAttachment,
    IssueLocation,
    IssueStatusHistory,
    ResolutionEvidence,
    VerificationRecord,
)
from app.schemas.prediction import (
    METHODOLOGY_VERSION,
    DataSufficiencyOut,
    HotspotRiskOut,
    PredictionOverviewOut,
)
from app.services import prediction_service

CAT_ROADS = uuid.UUID("60000000-0000-0000-0000-000000000001")
CAT_WATER = uuid.UUID("60000000-0000-0000-0000-000000000003")
REGION_COIMBATORE = uuid.UUID("30000000-0000-0000-0000-000000000003")
REGION_W01 = uuid.UUID("30000000-0000-0000-0000-000000000007")
REGION_W02 = uuid.UUID("30000000-0000-0000-0000-000000000008")
DEPT_ROADS = uuid.UUID("50000000-0000-0000-0000-000000000001")
DEPT_WATER = uuid.UUID("50000000-0000-0000-0000-000000000004")
CITIZEN_ID = uuid.UUID("a0000000-0000-0000-0000-000000000001")
FAKE_GEMINI_KEY = "fake-prediction-gemini-key-0001"
SECRET_SENTINEL = "PRED-PRIVATE-SENTINEL-DESC"
SECRET_ADDR = "77 Private Lane Secret"
EXACT_LAT = 11.016842
EXACT_LNG = 76.967418

FIXED_NOW = datetime(2026, 12, 26, 12, 0, 0, tzinfo=timezone.utc)


def _settings(**overrides) -> Settings:
    defaults = {
        "ai_enabled": True,
        "ai_provider": "gemini",
        "gemini_api_key": FAKE_GEMINI_KEY,
        "gemini_api_base_url": "https://generativelanguage.googleapis.com/v1beta",
        "ai_model": "gemini-3.5-flash-lite",
        "ai_request_timeout_seconds": 10,
        "ai_max_output_tokens": 512,
    }
    defaults.update(overrides)
    return Settings(**defaults)


def _make_auth(
    role_code: str,
    *,
    dept_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
) -> AuthContext:
    return AuthContext(
        user_id=user_id or uuid.uuid4(),
        email=f"{role_code}@test.local",
        full_name=role_code,
        phone=None,
        preferred_language="en",
        is_demo_account=True,
        roles=[{"role_code": role_code, "department_id": dept_id, "region_id": region_id}],
        role_codes=[role_code],
        permissions=["analytics:view_scoped"],
        department_ids=[dept_id] if dept_id else [],
        region_ids=[region_id] if region_id else [],
        auth_source="demo_local",
    )


def _seed_issue(
    session,
    *,
    ref_code: str,
    cat_id: uuid.UUID,
    region_id: uuid.UUID,
    dept_id: uuid.UUID,
    submitted_at: datetime,
    status: str = "submitted",
    safety: bool = False,
    asset_id: uuid.UUID | None = None,
) -> CivicIssue:
    iss = CivicIssue(
        reference_code=ref_code,
        reporter_id=CITIZEN_ID,
        category_id=cat_id,
        region_id=region_id,
        current_department_id=dept_id,
        asset_id=asset_id,
        title=SECRET_SENTINEL,
        description=SECRET_SENTINEL,
        status=status,
        priority_level="medium",
        priority_score=50.0,
        priority_breakdown={"formula_version": "v2"},
        safety_hazard_flag=safety,
        is_public=True,
        is_demo_data=True,
        submitted_at=submitted_at,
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
    return iss


def _mock_interaction(json_obj: dict, model: str = "gemini-3.5-flash-lite") -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "id": "int_pred_001",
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


# ---------------------------------------------------------------------------
# 1. Schema Strictness & Bounds
# ---------------------------------------------------------------------------

def test_schema_rejects_extra_fields_and_enforces_bounds() -> None:
    with pytest.raises(ValidationError):
        DataSufficiencyOut(
            status="sufficient_data",
            total_issues=10,
            active_weeks=3,
            historical_span_days=20.0,
            min_issues_required=5,
            min_active_weeks_required=2,
            seasonal_analysis_available=False,
            seasonal_min_days_required=365,
            reason="ok",
            extra_field="forbidden",  # type: ignore[call-arg]
        )

    with pytest.raises(ValidationError):
        HotspotRiskOut(
            region_id=REGION_W01,
            region_code="W01",
            region_name="Ward W01",
            category_code="roads_potholes",
            category_name="Roads",
            risk_score=105.0,  # > 100 must fail
            risk_level="elevated",
            observed_issues=2,
            unresolved_issues=1,
            safety_hazard_issues=0,
            disputed_or_reopened_issues=0,
            recurring_cluster_count=0,
            factors=[],
        )


# ---------------------------------------------------------------------------
# 2. Pure Math Helpers (WMA, Slope, Zero Baseline)
# ---------------------------------------------------------------------------

def test_math_helpers_deterministic_and_zero_safe() -> None:
    assert prediction_service._compute_velocity_change_pct(4.0, 0.0) is None
    assert prediction_service._compute_velocity_change_pct(6.0, 4.0) == 50.0
    assert prediction_service._compute_weighted_moving_average([]) == 0.0
    # [1, 2, 3, 4] with weights [1, 2, 3, 4] -> (1+4+9+16)/10 = 3.0
    assert prediction_service._compute_weighted_moving_average([1, 2, 3, 4]) == 3.0
    assert prediction_service._compute_linear_slope([5]) == 0.0
    assert pytest.approx(prediction_service._compute_linear_slope([1, 3, 5, 7]), 0.001) == 2.0


# ---------------------------------------------------------------------------
# 3. Insufficient Data Honesty
# ---------------------------------------------------------------------------

def test_insufficient_data_returns_null_projection(test_env: Path) -> None:
    session = get_session_factory()()
    try:
        # Only 2 issues in 1 week -> below MIN_ISSUES (5) and MIN_ACTIVE_WEEKS (2)
        _seed_issue(
            session,
            ref_code="JS-PRED-INS-1",
            cat_id=CAT_ROADS,
            region_id=REGION_W01,
            dept_id=DEPT_ROADS,
            submitted_at=FIXED_NOW - timedelta(days=1),
        )
        _seed_issue(
            session,
            ref_code="JS-PRED-INS-2",
            cat_id=CAT_ROADS,
            region_id=REGION_W01,
            dept_id=DEPT_ROADS,
            submitted_at=FIXED_NOW - timedelta(days=2),
        )
        session.commit()

        admin = _make_auth("central_admin")
        out = prediction_service.get_prediction_overview(session, admin, now=FIXED_NOW)
        assert isinstance(out, PredictionOverviewOut)
        assert out.is_advisory is True
        assert out.read_only is True
        assert out.methodology_version == METHODOLOGY_VERSION
        assert out.data_sufficiency.status == "insufficient_data"
        assert out.data_sufficiency.seasonal_analysis_available is False
        assert out.volume_projection.projected_next_period is None
        assert out.volume_projection.moving_average_weekly is None
        assert out.volume_projection.linear_slope_per_week is None
        assert out.volume_projection.confidence_tier == "insufficient"
        assert any(p.recommendation_category == "data_collection" for p in out.preventive_priorities)
    finally:
        session.close()


# ---------------------------------------------------------------------------
# 4. Sufficient Forecast, Hotspot/Category/Asset Scoring & Zero-PII
# ---------------------------------------------------------------------------

def test_sufficient_data_forecast_scores_and_zero_pii(test_env: Path) -> None:
    session = get_session_factory()()
    try:
        asset = session.execute(select(InfrastructureAsset).limit(1)).scalar_one()
        asset.condition_status = "needs_attention"
        session.flush()

        # 8 road issues across 4 distinct weeks in W01 + 2 water issues in W02
        offsets = [2, 3, 9, 10, 16, 23, 24, 25]
        for idx, days_ago in enumerate(offsets):
            iss = _seed_issue(
                session,
                ref_code=f"JS-PRED-RD-{idx}",
                cat_id=CAT_ROADS,
                region_id=REGION_W01,
                dept_id=DEPT_ROADS,
                submitted_at=FIXED_NOW - timedelta(days=days_ago),
                status="submitted" if idx % 2 == 0 else "resolved",
                safety=(idx < 4),
                asset_id=asset.id if idx < 3 else None,
            )
            if idx == 0:
                session.add(
                    Dispute(
                        issue_id=iss.id,
                        raised_by=CITIZEN_ID,
                        reason_code="not_fixed",
                        description=SECRET_SENTINEL,
                        status="open",
                    )
                )
            if idx == 1:
                session.add(
                    IssueStatusHistory(
                        issue_id=iss.id,
                        from_status="resolved",
                        to_status="reopened",
                        created_at=FIXED_NOW - timedelta(days=1),
                    )
                )

        for idx, days_ago in enumerate([4, 18]):
            _seed_issue(
                session,
                ref_code=f"JS-PRED-WT-{idx}",
                cat_id=CAT_WATER,
                region_id=REGION_W02,
                dept_id=DEPT_WATER,
                submitted_at=FIXED_NOW - timedelta(days=days_ago),
            )
        session.commit()

        # 1. Central admin sees sufficient forecast + heuristic scores
        central = _make_auth("central_admin")
        out = prediction_service.get_prediction_overview(
            session, central, window_days=56, forecast_days=30, now=FIXED_NOW
        )
        assert out.data_sufficiency.status == "sufficient_data"
        assert out.data_sufficiency.total_issues == 10
        assert out.data_sufficiency.active_weeks >= 4
        assert out.data_sufficiency.seasonal_analysis_available is False
        proj = out.volume_projection.projected_next_period
        assert proj is not None
        assert 0.0 <= proj.low <= proj.mid <= proj.high
        assert out.volume_projection.confidence_tier in {"low", "medium", "high"}

        # Hotspot score bounded 0–100 & factor contributions sum accurately
        assert len(out.hotspot_risks) == 2
        top_hotspot = out.hotspot_risks[0]
        assert top_hotspot.category_code == "roads_potholes"
        assert 0.0 <= top_hotspot.risk_score <= 100.0
        assert abs(sum(f.contribution for f in top_hotspot.factors) - top_hotspot.risk_score) < 0.2
        assert top_hotspot.classification == "statistical_heuristic"

        # Asset watchlist includes our degraded asset and omits exact coordinates
        watched = next(a for a in out.asset_watchlist if a.asset_id == asset.id)
        assert watched.watch_score > 0.0
        assert watched.recurring_issue_count >= 2
        assert "latitude" not in watched.model_dump()
        assert "longitude" not in watched.model_dump()

        # Zero PII / private text / exact coordinates anywhere in serialized output
        dumped = json.dumps(out.model_dump(mode="json"))
        assert SECRET_SENTINEL not in dumped
        assert SECRET_ADDR not in dumped
        assert str(CITIZEN_ID) not in dumped
        assert str(EXACT_LAT) not in dumped
        assert str(EXACT_LNG) not in dumped

        # 2. Department scope isolation (dept_supervisor for Roads must NOT see Water)
        roads_sup = _make_auth("dept_supervisor", dept_id=DEPT_ROADS)
        sup_out = prediction_service.get_prediction_overview(session, roads_sup, now=FIXED_NOW)
        assert sup_out.data_sufficiency.total_issues == 8
        assert all(c.category_code == "roads_potholes" for c in sup_out.category_risks)

        # 3. Empty scope fails closed (zero rows, insufficient_data)
        empty_sup = _make_auth("dept_supervisor", dept_id=None, region_id=None)
        empty_out = prediction_service.get_prediction_overview(session, empty_sup, now=FIXED_NOW)
        assert empty_out.data_sufficiency.total_issues == 0
        assert empty_out.data_sufficiency.status == "insufficient_data"
        assert empty_out.hotspot_risks == []
        assert empty_out.asset_watchlist == []

        # 4. Platform admin redaction flag preserved
        plat = _make_auth("platform_admin")
        plat_out = prediction_service.get_prediction_overview(session, plat, now=FIXED_NOW)
        assert plat_out.is_platform_admin_redacted is True
    finally:
        session.close()


# ---------------------------------------------------------------------------
# 5. Optional AI Narrative Helper & Read-Only Guarantee
# ---------------------------------------------------------------------------

def test_narrative_mocked_llm_bilingual_fallback_pii_free_and_read_only(test_env: Path) -> None:
    session = get_session_factory()()
    try:
        for idx, days_ago in enumerate([1, 2, 8, 9, 15, 22]):
            _seed_issue(
                session,
                ref_code=f"JS-NARR-{idx}",
                cat_id=CAT_ROADS,
                region_id=REGION_W01,
                dept_id=DEPT_ROADS,
                submitted_at=FIXED_NOW - timedelta(days=days_ago),
                safety=(idx == 0),
            )
        session.commit()

        def db_counts() -> dict[str, int]:
            return {
                "issues": session.execute(select(func.count(CivicIssue.id))).scalar_one(),
                "attachments": session.execute(select(func.count(IssueAttachment.id))).scalar_one(),
                "evidence": session.execute(select(func.count(ResolutionEvidence.id))).scalar_one(),
                "verifications": session.execute(select(func.count(VerificationRecord.id))).scalar_one(),
                "audits": session.execute(select(func.count(AuditLog.id))).scalar_one(),
            }

        before = db_counts()
        overview = prediction_service.get_prediction_overview(
            session, _make_auth("central_admin"), now=FIXED_NOW
        )
        assert db_counts() == before

        seen_prompts: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content.decode("utf-8"))
            seen_prompts.append(body["input"])
            return _mock_interaction(
                {
                    "summary": f"Observed 6 issues with key {FAKE_GEMINI_KEY} safely scrubbed.",
                    "key_observations": ["Recent velocity remained steady across weeks."],
                    "recommended_focus": ["Review open roads complaints in Ward W01."],
                }
            )

        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            narr_llm = prediction_service.generate_prediction_narrative(
                overview, language="en", settings=_settings(), client=client
            )
        assert narr_llm.source_mode == "llm"
        assert narr_llm.model == "gemini-3.5-flash-lite"
        assert FAKE_GEMINI_KEY not in narr_llm.summary
        assert "[REDACTED]" in narr_llm.summary
        assert SECRET_SENTINEL not in seen_prompts[0]
        assert SECRET_ADDR not in seen_prompts[0]
        assert str(CITIZEN_ID) not in seen_prompts[0]
        assert str(EXACT_LAT) not in seen_prompts[0]

        # Tamil deterministic fallback when key missing
        narr_ta = prediction_service.generate_prediction_narrative(
            overview, language="ta", settings=_settings(gemini_api_key="")
        )
        assert narr_ta.source_mode == "rule_based_fallback"
        assert narr_ta.fallback_reason == "AI_NOT_CONFIGURED"
        assert narr_ta.model is None
        assert narr_ta.language == "ta"
        assert "வழிகாட்டுதல்" in narr_ta.disclaimer

        # Provider timeout -> honest EN fallback
        def timeout_handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("timeout")

        with httpx.Client(transport=httpx.MockTransport(timeout_handler)) as client:
            narr_to = prediction_service.generate_prediction_narrative(
                overview, language="en", settings=_settings(), client=client
            )
        assert narr_to.source_mode == "rule_based_fallback"
        assert narr_to.fallback_reason == "AI_TIMEOUT"
        assert narr_to.model is None

        # Insufficient data skips Gemini call completely
        empty_overview = prediction_service.get_prediction_overview(
            session, _make_auth("dept_supervisor", dept_id=None), now=FIXED_NOW
        )
        narr_ins = prediction_service.generate_prediction_narrative(
            empty_overview, language="en", settings=_settings()
        )
        assert narr_ins.source_mode == "rule_based_fallback"
        assert narr_ins.fallback_reason == "INSUFFICIENT_DATA"

        # Zero DB writes confirmed
        assert db_counts() == before
    finally:
        session.close()
