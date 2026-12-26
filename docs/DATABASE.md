# JanaSetu — Database Documentation

Engine: **PostgreSQL** via Supabase (`JanaSetu-India`, South Asia / Mumbai) with portable **SQLAlchemy 2.0** ORM (`backend/app/models/entities.py`) supporting isolated **SQLite** for offline dev/testing.  
Total application tables: **27** (24 core entities + 3 join/association tables). Live audit verified **27/27 RLS enabled**, **9 policies**, **63 FKs**, and **71 indexes**.

---

## 1. SQL Scripts & Migration Order (`backend/database/`)

Execute sequentially inside the Supabase SQL Editor:
1. `001_check_postgis.sql` — Read-only diagnostic checking PostGIS availability, installed extension schemas, and `rls_auto_enable` triggers.
2. `002_schema.sql` — Installs `pgcrypto` in schema `extensions` (isolated from `public` DDL triggers), creates all 27 tables with PK/FK/UNIQUE/CHECK constraints, indexes, and `set_updated_at()` trigger (`SET search_path = pg_catalog, public`).
3. `003_rls_policies.sql` — Enables Row Level Security on all 27 tables and applies 9 idempotent baseline policies (default-deny on private tables).
4. `004_seed_coimbatore.sql` — Idempotent simulated Coimbatore seed data (8 roles, 14 permissions, 8 gov levels, 10 regions, 4 local bodies, 8 departments, 8 categories with `name_ta`, 10 jurisdiction rules, 6 assets, 4 public projects, 6 demo users).

> **Note:** Geo distance calculations use pure-Python indexed bounding-box + Haversine fallback (`app/utils/geo.py`), so the platform runs reliably with or without PostGIS installed.

## 2. Exact 27 Application Tables (`Base.metadata.tables`)

| Table | Cols | FKs | ORM Indexes | Purpose |
|---|---:|---:|---:|---|
| `administrative_regions` | 12 | 1 | 2 | Hierarchical country → state → district → zone → ward (`parent_region_id`, `name_ta`) |
| `audit_logs` | 11 | 3 | 3 | Append-only relational audit records (`summary_json` redacted on read) |
| `citizen_feedback` | 8 | 2 | 0 | Reporter (`feedback_type='reporter'`) & independent community (`'community'`) feedback |
| `civic_issues` | 27 | 9 | 5 | Core issue record (`reference_code`, `status`, `priority_score`, `priority_breakdown`, `is_public`) |
| `department_jurisdictions` | 11 | 4 | 1 | Rule-based routing table (`category_id`, `region_id`, `asset_class`, `match_priority`, `notes`) |
| `departments` | 13 | 3 | 2 | Simulated local/state/central departments (`sla_target_hours`, `name_ta`) |
| `disputes` | 10 | 3 | 2 | Citizen disputes (`reason_code`, `status`, `reviewed_by`, `resolution_note`) |
| `government_levels` | 5 | 0 | 0 | 8 government tiers (`tier_order`, `name_ta`) |
| `infrastructure_assets` | 13 | 2 | 2 | Simulated roads, drains, pipelines, streetlight zones (`condition_status`) |
| `issue_assignments` | 10 | 6 | 2 | Assignment/reassignment audit trail (`auto_route`, `manual_assign`, `reassignment`) |
| `issue_attachments` | 14 | 2 | 2 | Citizen before-photo metadata (`storage_path`, `sha256_hash`, `exif_metadata`) |
| `issue_categories` | 9 | 0 | 0 | 8 civic categories (`base_severity`, `default_sla_hours`, `name_ta`) |
| `issue_communications` | 7 | 2 | 1 | Two-way messages (`is_internal` separates citizen-visible vs. staff-only notes) |
| `issue_locations` | 9 | 1 | 2 | Exact private `latitude`/`longitude`/`address_text` + rounded `public_lat`/`public_lng` (~110 m) |
| `issue_relations` | 9 | 3 | 0 | Suggested/confirmed/dismissed duplicate & related links (`similarity_score`, `distance_meters`) |
| `issue_status_history` | 8 | 2 | 1 | Chronological status transitions (`from_status`, `to_status`, `public_note`, `internal_note`) |
| `local_bodies` | 10 | 2 | 0 | Simulated corporations/municipalities (`name_ta`) |
| `notifications` | 8 | 2 | 1 | Owner-scoped in-app alerts (`user_id`, `issue_id`, `notification_type`, `is_read`) |
| `permissions` | 4 | 0 | 0 | 14 canonical RBAC permissions (`issue:create`, `audit:view_scoped`, etc.) |
| `public_projects` | 14 | 2 | 0 | Source-attributed simulated public civic works |
| `resolution_evidence` | 16 | 2 | 2 | Gov after-repair evidence (`storage_path`, `sha256_hash`, `cv_signals`, `work_summary`) |
| `role_permissions` | 2 | 2 | 0 | Join table linking `roles` ↔ `permissions` |
| `roles` | 6 | 0 | 0 | 8 canonical role definitions (`is_government_role`, `name_ta`) |
| `user_profiles` | 9 | 2 | 0 | Profile metadata (`full_name`, `phone`, `preferred_language`, `home_region_id`) |
| `user_roles` | 8 | 5 | 0 | Scoped role assignments (`role_id`, `region_id`, `department_id`, `is_active`) |
| `users` | 7 | 0 | 0 | Core user identity (`id`, `email`, `is_active`, `is_demo_account`) |
| `verification_records` | 8 | 3 | 0 | Independent human verification decisions (`decision`, `checklist_json`, `remarks`) |

## 3. Core Entity Relationships

- `users` 1:1 `user_profiles`, 1:N `user_roles`, 1:N `notifications`, 1:N `civic_issues` (as `reporter_id`).
- `roles` M:N `permissions` via `role_permissions`.
- `administrative_regions` self-references `parent_region_id` (cycle-safe BFS expansion in `scope_service.py` and ancestor walk in `routing_service.py` / `notification_service.py`).
- `civic_issues` 1:1 `issue_locations`, 1:N `issue_attachments`, 1:N `issue_assignments`, 1:N `issue_status_history`, 1:N `issue_communications`, 1:N `issue_relations`, 1:N `resolution_evidence`, 1:N `verification_records`, 1:N `citizen_feedback`, 1:N `disputes`.

## 4. Row Level Security (RLS) Policies (`003_rls_policies.sql`)

RLS is enabled (`ENABLE ROW LEVEL SECURITY`) on **all 27 tables**. Baseline explicit policies (9 total):
1. `public_read_government_levels`
2. `public_read_regions`
3. `public_read_local_bodies`
4. `public_read_departments`
5. `public_read_issue_categories`
6. `public_read_projects`
7. `self_read_user_profile`
8. `self_update_user_profile` *(FastAPI allowlists safe fields only)*
9. `self_read_notifications`

All remaining private operational tables (`civic_issues`, `issue_locations`, `issue_attachments`, `resolution_evidence`, `verification_records`, `disputes`, `audit_logs`, etc.) are **default-deny** to browser clients using the anon key and are accessed strictly through FastAPI after JWT + RBAC + scope verification.

## 5. Access & Production Connection Patterns

- FastAPI connects via SQLAlchemy `psycopg2` Session Pooler (`?sslmode=require`, `pool_pre_ping=True`).
- Local development/testing uses SQLite with `PRAGMA foreign_keys=ON` enabled on every connection.
- **Production fail-fast (`database.py`):** When `APP_ENV=production`, empty/missing or `sqlite:*` `DATABASE_URL` raises `RuntimeError` immediately.
- **JSON snapshots:** `civic_issues.priority_breakdown` preserves `original_calculated` alongside `manual_override` so overrides never erase formula v2 history; `resolution_evidence.cv_signals` stores SHA-256 reuse booleans and `cv_advisory_v1` signals.
- **Parameterized queries only:** Zero string-interpolated SQL across the codebase.
