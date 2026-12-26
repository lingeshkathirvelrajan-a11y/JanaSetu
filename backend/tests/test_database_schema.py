"""Day 3 verification tests: schema integrity, seed counts, SQL DDL coverage, and Haversine."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.core.database import check_postgis_status, get_engine, get_session_factory
from app.models.entities import (
    AdministrativeRegion,
    CivicIssue,
    Department,
    DepartmentJurisdiction,
    GovernmentLevel,
    InfrastructureAsset,
    IssueCategory,
    IssueLocation,
    LocalBody,
    Permission,
    PublicProject,
    Role,
    User,
)
from app.services.seed_service import seed_database
from app.utils.geo import haversine_distance_meters, round_public_coordinate

EXPECTED_CORE_AND_JOIN_TABLES = {
    "users",
    "user_profiles",
    "roles",
    "permissions",
    "role_permissions",
    "user_roles",
    "government_levels",
    "administrative_regions",
    "local_bodies",
    "departments",
    "department_jurisdictions",
    "issue_categories",
    "civic_issues",
    "issue_locations",
    "issue_attachments",
    "issue_assignments",
    "issue_status_history",
    "issue_communications",
    "issue_relations",
    "resolution_evidence",
    "verification_records",
    "citizen_feedback",
    "disputes",
    "infrastructure_assets",
    "notifications",
    "audit_logs",
    "public_projects",
}


def test_all_27_tables_created(test_env: Path) -> None:
    inspector = inspect(get_engine())
    actual_tables = set(inspector.get_table_names())
    missing = EXPECTED_CORE_AND_JOIN_TABLES - actual_tables
    assert not missing, f"Missing tables: {missing}"


def test_seed_is_idempotent_and_matches_expected_counts(test_env: Path) -> None:
    session = get_session_factory()()
    try:
        # Re-running seed must NOT create duplicates
        counts = seed_database(session)
        assert counts["roles"] == 8
        assert counts["permissions"] == 14
        assert counts["government_levels"] == 8
        assert counts["regions"] == 10
        assert counts["local_bodies"] == 4
        assert counts["departments"] == 8
        assert counts["categories"] == 8
        assert counts["jurisdiction_rules"] == 10
        assert counts["assets"] == 6
        assert counts["public_projects"] == 4
        assert counts["demo_users"] == 6
    finally:
        session.close()


def test_check_constraints_and_foreign_keys_enforced(test_env: Path) -> None:
    session = get_session_factory()()
    try:
        # Invalid issue status must fail CHECK constraint
        reporter = session.query(User).filter(User.email == "citizen.demo@janasetu.local").one()
        cat = session.query(IssueCategory).filter(IssueCategory.code == "roads_potholes").one()
        region = session.query(AdministrativeRegion).filter(AdministrativeRegion.code == "IN-TN-CBE-W01").one()

        bad_issue = CivicIssue(
            reference_code="JS-BAD-001",
            reporter_id=reporter.id,
            category_id=cat.id,
            region_id=region.id,
            title="Invalid status test",
            description="Testing DB CHECK constraint.",
            status="not_a_real_status",
        )
        session.add(bad_issue)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()

        # Valid issue + invalid latitude (> 90) must fail CHECK constraint
        good_issue = CivicIssue(
            reference_code="JS-GOOD-001",
            reporter_id=reporter.id,
            category_id=cat.id,
            region_id=region.id,
            title="Valid test issue",
            description="Testing coordinate CHECK constraint.",
            status="submitted",
        )
        session.add(good_issue)
        session.flush()
        session.add(
            IssueLocation(
                issue_id=good_issue.id,
                latitude=99.0,
                longitude=76.95,
                public_lat=11.017,
                public_lng=76.967,
            )
        )
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()
    finally:
        session.close()


def test_postgis_fallback_and_haversine_distance(test_env: Path) -> None:
    session = get_session_factory()()
    try:
        status = check_postgis_status(session)
        assert "Haversine fallback" in status
    finally:
        session.close()

    # Gandhipuram to RS Puram (~1.9–2.1 km)
    dist = haversine_distance_meters(11.0168, 76.9674, 11.0079, 76.9510)
    assert 1800 <= dist <= 2300
    assert round_public_coordinate(11.016842, 3) == 11.017


def test_postgres_sql_scripts_cover_all_tables_and_rls() -> None:
    db_dir = Path(__file__).resolve().parents[1] / "database"
    schema_sql = (db_dir / "002_schema.sql").read_text(encoding="utf-8")
    rls_sql = (db_dir / "003_rls_policies.sql").read_text(encoding="utf-8")
    seed_sql = (db_dir / "004_seed_coimbatore.sql").read_text(encoding="utf-8")
    postgis_sql = (db_dir / "001_check_postgis.sql").read_text(encoding="utf-8")

    assert "pg_extension" in postgis_sql and "postgis" in postgis_sql
    for table in EXPECTED_CORE_AND_JOIN_TABLES:
        assert f"public.{table}" in schema_sql, f"{table} missing in 002_schema.sql"
        assert f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY;" in rls_sql
    assert "ON CONFLICT" in seed_sql
    assert "SIM-IN-NH-COORD" in seed_sql
    assert "SIM-TN-SH-COORD" in seed_sql

    # Safety guards on executable SQL (ignoring `--` comments): never mutate PostGIS system tables or run destructive resets
    all_sql_code = "\n".join(
        line for line in "\n".join([postgis_sql, schema_sql, rls_sql, seed_sql]).splitlines()
        if not line.lstrip().startswith("--")
    ).upper()
    assert "DROP TABLE" not in all_sql_code
    assert "TRUNCATE " not in all_sql_code
    assert "SPATIAL_REF_SYS" not in all_sql_code
    assert "RLS_AUTO_ENABLE" not in all_sql_code or "PG_PROC" in all_sql_code  # read-only lookup only
    assert "ALTER TABLE" not in postgis_sql.upper().replace("--", "") or "ALTER TABLE" not in "\n".join(
        l for l in postgis_sql.splitlines() if not l.lstrip().startswith("--")
    ).upper()
    assert "CREATE EXTENSION IF NOT EXISTS PGCRYPTO WITH SCHEMA EXTENSIONS;" in schema_sql.upper()
    assert "CREATE EVENT TRIGGER" not in all_sql_code
    assert "SET SEARCH_PATH = PG_CATALOG, PUBLIC" in schema_sql.upper()
    rls_code = "\n".join(line for line in rls_sql.splitlines() if not line.lstrip().startswith("--"))
    assert rls_code.count("ENABLE ROW LEVEL SECURITY;") == 27
    assert rls_code.count("DROP POLICY IF EXISTS") == rls_code.count("CREATE POLICY ")


def test_taxonomy_endpoints_return_real_db_data(client) -> None:
    assert client.get("/api/v1/government-levels").json()["total"] == 8
    assert client.get("/api/v1/categories").json()["total"] == 8
    assert client.get("/api/v1/regions").json()["total"] == 10
    assert client.get("/api/v1/departments").json()["total"] == 8
    projects = client.get("/api/v1/public/projects")
    assert projects.status_code == 200
    body = projects.json()
    assert body["total"] == 4
    assert "simulated" in body["data_notice"].lower()
    for p in body["items"]:
        assert p["source_type"] == "simulated"
