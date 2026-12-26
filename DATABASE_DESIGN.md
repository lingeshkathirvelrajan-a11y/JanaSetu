# DATABASE DESIGN — JANASETU (जनसेतु)

This document defines the relational PostgreSQL schema for JanaSetu (hosted on Supabase). It covers all **24 core entities**, supporting junction/relation tables, primary/foreign keys, constraints, indexes, PostGIS evaluation strategy, Row Level Security (RLS) considerations, and data retention/privacy rules.

> **Beginner Note:** A **relational database** stores data in connected tables (like linked spreadsheets) so each fact lives in **one place** (normalization). Foreign keys guarantee you cannot assign an issue to a department that doesn't exist.

---

## 1. PostGIS Evaluation Strategy

Before relying on PostGIS spatial column types (`geography(Point, 4326)`), Day 3 will verify availability in Supabase:
```sql
SELECT extname, extversion FROM pg_extension WHERE extname = 'postgis';
```
- **Primary Baseline (always included):** Store `latitude` (`NUMERIC(9,6)`) and `longitude` (`NUMERIC(9,6)`) with B-tree composite index + CHECK constraints (`lat BETWEEN -90 AND 90`, `lng BETWEEN -180 AND 180`).
- **If PostGIS is enabled:** Optionally add a generated or maintained `geom GEOGRAPHY(Point, 4326)` column with a GiST index for fast `ST_DWithin` proximity queries.
- **If PostGIS is NOT used:** Use our indexed bounding-box pre-filter + Haversine distance formula in SQL/Python. At Coimbatore pilot scale (hundreds to tens of thousands of issues), this is fast, simple, and portable.

---

## 2. Entity-Relationship Overview (Simplified)

```text
users 1───1 user_profiles
users *───* roles (via user_roles, scoped by region_id / department_id)
roles *───* permissions (via role_permissions)

government_levels 1───* local_bodies
administrative_regions (self-ref parent_region_id) 1───* local_bodies
local_bodies 1───* departments
departments 1───* department_jurisdictions *───1 issue_categories

civic_issues *───1 issue_categories
civic_issues *───1 users (reporter_id)
civic_issues *───1 departments (current_department_id)
civic_issues *───0..1 infrastructure_assets
civic_issues 1───1 issue_locations
civic_issues 1───* issue_attachments
civic_issues 1───* issue_assignments
civic_issues 1───* issue_status_history
civic_issues 1───* issue_communications
civic_issues 1───* resolution_evidence
civic_issues 1───* verification_records
civic_issues 1───* citizen_feedback
civic_issues 1───* disputes
civic_issues *───* civic_issues (via issue_relations for duplicates/related links)

users 1───* notifications
users 0..1───* audit_logs
administrative_regions / local_bodies / departments 1───* public_projects
```

---

## 3. Core Entity Definitions (24 Required Entities)

Common audit columns used on most mutable tables:
- `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`
- `updated_at TIMESTAMPTZ NOT NULL DEFAULT now()`

All primary keys use `UUID DEFAULT gen_random_uuid()` (safe for distributed IDs, avoids enumerable integer URLs like `/issues/1`, `/issues/2`). Human-readable issue reference numbers (e.g., `JS-CBE-2026-000142`) are stored as a separate `UNIQUE` field `reference_code`.

### Group 1 — Identity & Access Control

#### 1. `users`
- Mirrors/links Supabase `auth.users(id)` so all foreign keys remain inside the `public` schema cleanly.
- **Columns:**
  - `id UUID PK` (matches `auth.users.id`)
  - `email VARCHAR(255) UNIQUE NOT NULL`
  - `is_active BOOLEAN NOT NULL DEFAULT true`
  - `is_demo_account BOOLEAN NOT NULL DEFAULT false`
  - `last_login_at TIMESTAMPTZ NULL`
  - `created_at`, `updated_at`
- **Privacy:** Never returned in public API responses.

#### 2. `user_profiles`
- **Columns:**
  - `user_id UUID PK FK -> users(id) ON DELETE CASCADE`
  - `full_name VARCHAR(150) NOT NULL`
  - `phone VARCHAR(20) NULL` *(private; masked/omitted on public views)*
  - `preferred_language VARCHAR(10) NOT NULL DEFAULT 'en'` (`en`, `ta`)
  - `home_region_id UUID NULL FK -> administrative_regions(id)`
  - `avatar_url TEXT NULL`
  - `is_verified_demo BOOLEAN NOT NULL DEFAULT false`
  - `created_at`, `updated_at`

#### 3. `roles`
- **Columns:**
  - `id UUID PK`
  - `code VARCHAR(40) UNIQUE NOT NULL`
    - Values: `public_visitor`, `citizen`, `dept_operator`, `dept_supervisor`, `district_admin`, `state_admin`, `central_admin`, `platform_admin`
  - `name_en VARCHAR(100) NOT NULL`
  - `name_ta VARCHAR(100) NULL`
  - `is_government_role BOOLEAN NOT NULL DEFAULT false`
  - `description TEXT`

#### 4. `permissions`
- **Columns:**
  - `id UUID PK`
  - `code VARCHAR(80) UNIQUE NOT NULL` (e.g., `issue:create`, `issue:assign`, `verification:approve`, `analytics:view_dept`)
  - `module VARCHAR(40) NOT NULL`
  - `description TEXT`

*(Supporting Junction Tables)*
- **`role_permissions`:** `(role_id FK, permission_id FK)` composite PK.
- **`user_roles`:** `id UUID PK`, `user_id FK -> users`, `role_id FK -> roles`, `region_id UUID NULL FK -> administrative_regions`, `department_id UUID NULL FK -> departments`, `is_active BOOLEAN DEFAULT true`, `granted_by UUID NULL FK -> users`, `created_at`.
  - **Constraint:** Partial unique index preventing duplicate active `(user_id, role_id, COALESCE(region_id, zero_uuid), COALESCE(department_id, zero_uuid))`.

---

### Group 2 — Administrative Hierarchy & Routing

#### 5. `government_levels`
- **Columns:**
  - `id UUID PK`
  - `code VARCHAR(40) UNIQUE NOT NULL` (`central`, `state`, `district`, `municipal_corporation`, `municipality`, `town_panchayat`, `village_panchayat`, `specialised_agency`)
  - `name_en VARCHAR(100) NOT NULL`
  - `name_ta VARCHAR(100) NULL`
  - `tier_order SMALLINT NOT NULL` (1 = central … 8 = village/specialised)

#### 6. `administrative_regions`
- Self-referencing hierarchy supporting nationwide expansion.
- **Columns:**
  - `id UUID PK`
  - `parent_region_id UUID NULL FK -> administrative_regions(id)`
  - `region_type VARCHAR(30) NOT NULL` (`country`, `state`, `district`, `zone`, `ward`, `town`, `village`)
  - `code VARCHAR(40) UNIQUE NOT NULL` (e.g., `IN`, `IN-TN`, `IN-TN-CBE`, `IN-TN-CBE-W01`)
  - `name_en VARCHAR(150) NOT NULL`
  - `name_ta VARCHAR(150) NULL`
  - `center_lat NUMERIC(9,6) NULL`, `center_lng NUMERIC(9,6) NULL`
  - `is_pilot_region BOOLEAN NOT NULL DEFAULT false`
  - `is_simulated BOOLEAN NOT NULL DEFAULT true`
  - `created_at`, `updated_at`
- **Indexes:** `(parent_region_id)`, `(region_type)`.

#### 7. `local_bodies`
- **Columns:**
  - `id UUID PK`
  - `government_level_id UUID NOT NULL FK -> government_levels(id)`
  - `region_id UUID NOT NULL FK -> administrative_regions(id)`
  - `code VARCHAR(50) UNIQUE NOT NULL` (e.g., `SIM-CCMC`)
  - `name_en VARCHAR(200) NOT NULL`
  - `name_ta VARCHAR(200) NULL`
  - `is_simulated BOOLEAN NOT NULL DEFAULT true`
  - `is_active BOOLEAN NOT NULL DEFAULT true`
  - `created_at`, `updated_at`

#### 8. `departments`
- **Columns:**
  - `id UUID PK`
  - `local_body_id UUID NULL FK -> local_bodies(id)`
  - `government_level_id UUID NOT NULL FK -> government_levels(id)`
  - `region_id UUID NOT NULL FK -> administrative_regions(id)`
  - `code VARCHAR(50) UNIQUE NOT NULL` (e.g., `SIM-CBE-ROADS`)
  - `name_en VARCHAR(200) NOT NULL`
  - `name_ta VARCHAR(200) NULL`
  - `contact_label VARCHAR(150) NULL` *(generic desk label only, no real personal contact)*
  - `sla_target_hours INTEGER NOT NULL DEFAULT 72` *(simulated target for analytics)*
  - `is_simulated BOOLEAN NOT NULL DEFAULT true`
  - `is_active BOOLEAN NOT NULL DEFAULT true`
  - `created_at`, `updated_at`
- **Indexes:** `(region_id, government_level_id)`, `(local_body_id)`.

#### 9. `department_jurisdictions`
- Configurable routing table mapping issue characteristics to responsible departments.
- **Columns:**
  - `id UUID PK`
  - `department_id UUID NOT NULL FK -> departments(id)`
  - `category_id UUID NOT NULL FK -> issue_categories(id)`
  - `region_id UUID NOT NULL FK -> administrative_regions(id)`
  - `local_body_id UUID NULL FK -> local_bodies(id)`
  - `asset_class VARCHAR(50) NULL` (e.g., `local_road`, `state_highway`, `national_highway`, `storm_drain`, `drinking_water_pipe`)
  - `match_priority SMALLINT NOT NULL DEFAULT 100` *(higher wins)*
  - `notes TEXT`
  - `is_active BOOLEAN NOT NULL DEFAULT true`
  - `created_at`, `updated_at`
- **Indexes:** `(category_id, region_id, is_active, match_priority DESC)`.

#### 10. `issue_categories`
- **Columns:**
  - `id UUID PK`
  - `code VARCHAR(40) UNIQUE NOT NULL` (`roads_potholes`, `drainage_sewage`, `water_supply`, `streetlights`, `waste_management`, `public_facilities`, `blocked_roads`, `civic_disruptions`)
  - `name_en VARCHAR(120) NOT NULL`
  - `name_ta VARCHAR(120) NULL`
  - `description_en TEXT`
  - `base_severity SMALLINT NOT NULL DEFAULT 2 CHECK (base_severity BETWEEN 1 AND 4)`
  - `default_sla_hours INTEGER NOT NULL DEFAULT 72`
  - `icon_key VARCHAR(40) NULL`
  - `is_active BOOLEAN NOT NULL DEFAULT true`

---

### Group 3 — Core Civic Issue Lifecycle

#### 11. `civic_issues`
- **Columns:**
  - `id UUID PK`
  - `reference_code VARCHAR(30) UNIQUE NOT NULL` (e.g., `JS-CBE-2026-000101`)
  - `reporter_id UUID NOT NULL FK -> users(id)`
  - `category_id UUID NOT NULL FK -> issue_categories(id)`
  - `asset_id UUID NULL FK -> infrastructure_assets(id)`
  - `region_id UUID NOT NULL FK -> administrative_regions(id)`
  - `local_body_id UUID NULL FK -> local_bodies(id)`
  - `current_department_id UUID NULL FK -> departments(id)`
  - `assigned_operator_id UUID NULL FK -> users(id)`
  - `routing_rule_id UUID NULL FK -> department_jurisdictions(id)`
  - `asset_class_hint VARCHAR(50) NULL` (e.g., `local_road`, `state_highway`, `national_highway`)
  - `title VARCHAR(160) NOT NULL`
  - `description TEXT NOT NULL`
  - `status VARCHAR(30) NOT NULL` — CHECK IN: `submitted`, `under_review`, `assigned`, `in_progress`, `pending_verification`, `resolved`, `closed`, `disputed`, `reopened`, `duplicate`, `rejected`
  - `priority_level VARCHAR(20) NOT NULL DEFAULT 'medium'` — CHECK IN: `low`, `medium`, `high`, `critical`
  - `priority_score NUMERIC(5,2) NOT NULL DEFAULT 50.00`
  - `priority_breakdown JSONB NOT NULL DEFAULT '{}'`
  - `safety_hazard_flag BOOLEAN NOT NULL DEFAULT false`
  - `is_public BOOLEAN NOT NULL DEFAULT true`
  - `is_demo_data BOOLEAN NOT NULL DEFAULT false`
  - `routing_explanation TEXT NULL`
  - `duplicate_of_issue_id UUID NULL FK -> civic_issues(id)`
  - `submitted_at TIMESTAMPTZ NOT NULL DEFAULT now()`
  - `resolved_at TIMESTAMPTZ NULL`
  - `closed_at TIMESTAMPTZ NULL`
  - `created_at`, `updated_at`
- **Indexes:**
  - `(status, priority_level)`
  - `(current_department_id, status)`
  - `(region_id, category_id, submitted_at DESC)`
  - `(reporter_id, submitted_at DESC)`
  - `(assigned_operator_id, status)`

#### 12. `issue_locations`
- Separated from `civic_issues` so public endpoints can enforce clean coordinate/address separation.
- **Columns:**
  - `issue_id UUID PK FK -> civic_issues(id) ON DELETE CASCADE`
  - `latitude NUMERIC(9,6) NOT NULL CHECK (latitude BETWEEN -90 AND 90)`
  - `longitude NUMERIC(9,6) NOT NULL CHECK (longitude BETWEEN -180 AND 180)`
  - `public_lat NUMERIC(7,3) NOT NULL` *(rounded to ~110 m grid for public map privacy)*
  - `public_lng NUMERIC(7,3) NOT NULL`
  - `address_text VARCHAR(255) NULL` *(private / authorised staff only)*
  - `landmark_text VARCHAR(160) NULL` *(public-safe if non-identifying)*
  - `ward_label VARCHAR(80) NULL`
  - `location_source VARCHAR(30) NOT NULL DEFAULT 'map_pin'` (`map_pin`, `browser_gps`, `manual`)
  - *(Optional if PostGIS enabled on Day 3)* `geom GEOGRAPHY(Point, 4326) NULL`
- **Indexes:** `(latitude, longitude)`, `(public_lat, public_lng)`.

#### 13. `issue_attachments`
- Citizen "before" evidence and supporting files.
- **Columns:**
  - `id UUID PK`
  - `issue_id UUID NOT NULL FK -> civic_issues(id) ON DELETE CASCADE`
  - `uploaded_by UUID NOT NULL FK -> users(id)`
  - `storage_bucket VARCHAR(60) NOT NULL`
  - `storage_path TEXT UNIQUE NOT NULL`
  - `mime_type VARCHAR(60) NOT NULL`
  - `file_size_bytes INTEGER NOT NULL CHECK (file_size_bytes > 0)`
  - `sha256_hash CHAR(64) NOT NULL`
  - `width_px INTEGER NULL`, `height_px INTEGER NULL`
  - `exif_metadata JSONB NULL` *(explicitly stores `null` or `{"exif_present": false}` when absent)*
  - `quality_signals JSONB NULL` *(blur/brightness advisory flags)*
  - `is_public_permitted BOOLEAN NOT NULL DEFAULT false`
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`
- **Indexes:** `(issue_id)`, `(sha256_hash)` *(detects exact file reuse)*.

#### 14. `issue_assignments`
- Complete assignment and reassignment history.
- **Columns:**
  - `id UUID PK`
  - `issue_id UUID NOT NULL FK -> civic_issues(id) ON DELETE CASCADE`
  - `from_department_id UUID NULL FK -> departments(id)`
  - `to_department_id UUID NOT NULL FK -> departments(id)`
  - `from_operator_id UUID NULL FK -> users(id)`
  - `to_operator_id UUID NULL FK -> users(id)`
  - `assigned_by UUID NULL FK -> users(id)` *(NULL when auto-routed by system rule)*
  - `assignment_type VARCHAR(20) NOT NULL` (`auto_route`, `manual_assign`, `reassignment`, `escalation`)
  - `reason TEXT NULL`
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`
- **Indexes:** `(issue_id, created_at DESC)`, `(to_operator_id)`.

#### 15. `issue_status_history`
- Append-only chronological timeline of status changes.
- **Columns:**
  - `id UUID PK`
  - `issue_id UUID NOT NULL FK -> civic_issues(id) ON DELETE CASCADE`
  - `from_status VARCHAR(30) NULL`
  - `to_status VARCHAR(30) NOT NULL`
  - `changed_by UUID NULL FK -> users(id)`
  - `public_note TEXT NULL`
  - `internal_note TEXT NULL` *(strictly hidden from citizen/public APIs)*
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`
- **Indexes:** `(issue_id, created_at ASC)`.

#### 16. `issue_communications`
- Messages between citizen and assigned staff, plus internal staff notes.
- **Columns:**
  - `id UUID PK`
  - `issue_id UUID NOT NULL FK -> civic_issues(id) ON DELETE CASCADE`
  - `sender_id UUID NOT NULL FK -> users(id)`
  - `sender_role_label VARCHAR(60) NOT NULL` *(snapshot e.g. `Citizen` or `Roads Operator (Simulated)`)*
  - `message_text TEXT NOT NULL`
  - `is_internal BOOLEAN NOT NULL DEFAULT false`
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`
- **Indexes:** `(issue_id, created_at ASC)`.

*(Supporting Relation Table)*
- **`issue_relations`:** `id UUID PK`, `source_issue_id FK -> civic_issues`, `related_issue_id FK -> civic_issues`, `relation_type VARCHAR(20)` (`duplicate_of`, `related_to`, `recurring_near`), `similarity_score NUMERIC(4,3) NULL`, `distance_meters NUMERIC(8,2) NULL`, `status VARCHAR(20)` (`suggested`, `confirmed`, `dismissed`), `reviewed_by UUID NULL FK -> users`, `created_at`. UNIQUE `(source_issue_id, related_issue_id, relation_type)`.

---

### Group 4 — Verification, Feedback & Accountability

#### 17. `resolution_evidence`
- After-repair evidence submitted by department operators/supervisors.
- **Columns:**
  - `id UUID PK`
  - `issue_id UUID NOT NULL FK -> civic_issues(id) ON DELETE CASCADE`
  - `submitted_by UUID NOT NULL FK -> users(id)`
  - `storage_bucket VARCHAR(60) NOT NULL`
  - `storage_path TEXT UNIQUE NOT NULL`
  - `mime_type VARCHAR(60) NOT NULL`
  - `file_size_bytes INTEGER NOT NULL`
  - `sha256_hash CHAR(64) NOT NULL`
  - `width_px INTEGER NULL`, `height_px INTEGER NULL`
  - `captured_at_declared TIMESTAMPTZ NULL`
  - `exif_metadata JSONB NULL`
  - `cv_signals JSONB NULL` *(advisory OpenCV checks: blur, brightness, before/after difference, duplicate hash warning)*
  - `work_summary TEXT NOT NULL`
  - `is_public_permitted BOOLEAN NOT NULL DEFAULT false`
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`
- **Indexes:** `(issue_id, created_at DESC)`, `(sha256_hash)`.

#### 18. `verification_records`
- Human verification decisions (never auto-created as approved).
- **Columns:**
  - `id UUID PK`
  - `issue_id UUID NOT NULL FK -> civic_issues(id) ON DELETE CASCADE`
  - `evidence_id UUID NOT NULL FK -> resolution_evidence(id)`
  - `verifier_id UUID NOT NULL FK -> users(id)`
  - `decision VARCHAR(20) NOT NULL` (`approved`, `needs_rework`, `rejected`)
  - `checklist_json JSONB NOT NULL DEFAULT '{}'` *(e.g., location plausibility, before/after clarity, hash check reviewed)*
  - `remarks TEXT NOT NULL`
  - `verified_at TIMESTAMPTZ NOT NULL DEFAULT now()`
- **Business Rule (enforced in backend service):** `verifier_id != evidence.submitted_by` (separation of duties).

#### 19. `citizen_feedback`
- Stores both original reporter feedback and independent community feedback without duplicating tables.
- **Columns:**
  - `id UUID PK`
  - `issue_id UUID NOT NULL FK -> civic_issues(id) ON DELETE CASCADE`
  - `user_id UUID NOT NULL FK -> users(id)`
  - `feedback_type VARCHAR(20) NOT NULL` (`reporter`, `community`)
  - `rating SMALLINT NULL CHECK (rating BETWEEN 1 AND 5)`
  - `is_satisfied BOOLEAN NULL`
  - `comment TEXT NULL`
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`
- **Constraint:** UNIQUE `(issue_id, user_id, feedback_type)`.

#### 20. `disputes`
- **Columns:**
  - `id UUID PK`
  - `issue_id UUID NOT NULL FK -> civic_issues(id) ON DELETE CASCADE`
  - `raised_by UUID NOT NULL FK -> users(id)`
  - `reason_code VARCHAR(40) NOT NULL` (`not_fixed`, `partial_fix`, `wrong_location`, `poor_quality`, `unclear_evidence`, `other`)
  - `description TEXT NOT NULL`
  - `status VARCHAR(20) NOT NULL DEFAULT 'open'` (`open`, `under_review`, `upheld_reopened`, `dismissed`)
  - `reviewed_by UUID NULL FK -> users(id)`
  - `resolution_note TEXT NULL`
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`
  - `resolved_at TIMESTAMPTZ NULL`
- **Indexes:** `(status, created_at DESC)`, `(issue_id)`.

---

### Group 5 — Civic Intelligence, Transparency & Operations

#### 21. `infrastructure_assets`
- **Columns:**
  - `id UUID PK`
  - `asset_code VARCHAR(50) UNIQUE NOT NULL` (e.g., `SIM-RD-CBE-001`)
  - `asset_type VARCHAR(40) NOT NULL` (`local_road`, `state_highway`, `national_highway`, `storm_drain`, `water_pipeline`, `streetlight_zone`, `waste_point`, `public_facility`)
  - `name_en VARCHAR(160) NOT NULL`
  - `name_ta VARCHAR(160) NULL`
  - `region_id UUID NOT NULL FK -> administrative_regions(id)`
  - `owner_department_id UUID NULL FK -> departments(id)`
  - `latitude NUMERIC(9,6) NOT NULL`, `longitude NUMERIC(9,6) NOT NULL`
  - `condition_status VARCHAR(20) NOT NULL DEFAULT 'unknown'` (`good`, `fair`, `needs_attention`, `unknown`)
  - `is_simulated BOOLEAN NOT NULL DEFAULT true`
  - `created_at`, `updated_at`
- **Indexes:** `(region_id, asset_type)`, `(owner_department_id)`.

#### 22. `notifications`
- **Columns:**
  - `id UUID PK`
  - `user_id UUID NOT NULL FK -> users(id) ON DELETE CASCADE`
  - `issue_id UUID NULL FK -> civic_issues(id) ON DELETE CASCADE`
  - `notification_type VARCHAR(40) NOT NULL`
  - `title VARCHAR(160) NOT NULL`
  - `body TEXT NOT NULL`
  - `is_read BOOLEAN NOT NULL DEFAULT false`
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`
- **Indexes:** `(user_id, is_read, created_at DESC)`.

#### 23. `audit_logs`
- Append-only relational log of important system actions (*not* blockchain).
- **Columns:**
  - `id UUID PK`
  - `actor_id UUID NULL FK -> users(id)`
  - `actor_role VARCHAR(40) NULL`
  - `action VARCHAR(80) NOT NULL` (e.g., `issue.created`, `issue.reassigned`, `verification.approved`, `dispute.raised`)
  - `entity_type VARCHAR(50) NOT NULL`
  - `entity_id UUID NULL`
  - `region_id UUID NULL FK -> administrative_regions(id)`
  - `department_id UUID NULL FK -> departments(id)`
  - `summary_json JSONB NOT NULL DEFAULT '{}'` *(never store passwords, tokens, or raw PII here)*
  - `request_id VARCHAR(64) NULL`
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`
- **Indexes:** `(entity_type, entity_id)`, `(actor_id, created_at DESC)`, `(created_at DESC)`.

#### 24. `public_projects`
- Transparency records for public civic works, with mandatory source attribution.
- **Columns:**
  - `id UUID PK`
  - `project_code VARCHAR(50) UNIQUE NOT NULL`
  - `title_en VARCHAR(200) NOT NULL`
  - `title_ta VARCHAR(200) NULL`
  - `description TEXT NOT NULL`
  - `region_id UUID NOT NULL FK -> administrative_regions(id)`
  - `department_id UUID NULL FK -> departments(id)`
  - `status VARCHAR(30) NOT NULL` (`planned`, `in_progress`, `completed`, `on_hold`)
  - `estimated_budget_inr NUMERIC(14,2) NULL`
  - `source_name VARCHAR(160) NOT NULL`
  - `source_type VARCHAR(30) NOT NULL` (`simulated`, `official_public`)
  - `source_url TEXT NULL`
  - `last_updated_at TIMESTAMPTZ NOT NULL DEFAULT now()`
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`

---

## 4. Access Policies (Supabase RLS + FastAPI)

1. **Public Read-Only Safe Data:** Taxonomy tables (`government_levels`, `administrative_regions`, `local_bodies`, `departments`, `issue_categories`, `public_projects`) are non-sensitive read-only reference data.
2. **Restricted Tables:** `users`, `user_profiles`, `civic_issues`, `issue_locations`, `issue_attachments`, `issue_communications`, `resolution_evidence`, `verification_records`, `disputes`, `notifications`, `audit_logs` have RLS **enabled** with default deny for anonymous browser access.
3. **Backend Mediation:** FastAPI serves public aggregations and authorised records using explicit Pydantic response schemas (`Public*`, `Citizen*`, `Official*`) so raw tables are never exposed to the browser directly.
4. **Storage Policies:** Private bucket `janasetu-evidence-private` blocks direct public listing/download; FastAPI issues short-lived signed URLs only after checking user access to the parent issue.

---

## 5. Data Validation & Retention Considerations

- **No silent hard deletes:** Resolved/disputed/rejected issues and evidence remain linked for accountability; users or admins deactivate accounts (`is_active = false`) instead of deleting historical audit trails.
- **Retention note (production future):** Real-world deployment would require a formal personal-data retention schedule aligned with India's Digital Personal Data Protection (DPDP) Act 2023 (e.g., anonymising closed reporter links after a defined period while keeping aggregated infrastructure stats).
- **Seed Data Safety:** Every Coimbatore prototype record carries `is_demo_data = true` or `is_simulated = true` so demonstration records can be filtered or purged cleanly.
