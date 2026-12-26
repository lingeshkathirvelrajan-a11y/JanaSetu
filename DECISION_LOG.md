# DECISION LOG — JANASETU (जनसेतु)

This log records important architectural, product, security, and scope decisions using lightweight Architecture Decision Records (ADRs). Major changes must be added here with justification before updating implementation.

---

## ADR-001: Modular Monolith Architecture
- **Date:** 2026-12-24 | **Status:** Accepted
- **Context:** JanaSetu needs a maintainable, secure, full-stack prototype built in 15 days by a beginner-friendly team without unnecessary infrastructure complexity.
- **Decision:** Build a single FastAPI backend (layered modular monolith: `api/v1` → `services` → `repositories` → `models`) and a single React + TypeScript frontend. Do not introduce microservices, Kafka, Redis, or Kubernetes.
- **Consequences:** Faster development, easier debugging and testing, lower hosting cost, and clear module boundaries for future scaling if needed.

## ADR-002: Proposed Core Technology Stack
- **Date:** 2026-12-24 | **Status:** Accepted
- **Decision:**
  - Frontend: React, TypeScript, Vite, Tailwind CSS, Recharts, Leaflet + OpenStreetMap
  - Backend: Python, FastAPI (REST `/api/v1`)
  - Database & Services: PostgreSQL (Supabase), Supabase Auth, Supabase Storage
  - Image Processing: Python + OpenCV (`opencv-python-headless` for server compatibility)
  - Testing: Pytest + Playwright
  - Deployment: Vercel (frontend), Render (backend), Supabase (database/auth/storage)
- **Consequences:** Free-tier friendly, widely recognised in industry/placements, minimal paid API dependencies.

## ADR-003: Coimbatore Pilot with Nationwide Configurable Hierarchy
- **Date:** 2026-12-24 | **Status:** Accepted
- **Context:** Government responsibility varies across central, state, district, and local bodies. Hardcoding Coimbatore or assuming one department owns every issue would break scalability.
- **Decision:** Seed simulated pilot data for **Coimbatore, Tamil Nadu**, while storing regions as a self-referencing tree (`administrative_regions`), authorities in `government_levels` / `local_bodies` / `departments`, and routing rules in `department_jurisdictions`.
- **Consequences:** Expanding to other districts/states requires data configuration rather than rewriting backend logic.

## ADR-004: Strict Prototype Simulation & Non-Affiliation Policy
- **Date:** 2026-12-24 | **Status:** Accepted
- **Decision:** All government departments, official accounts, civic reports, and analytics metrics are clearly labelled as **Simulated / Demonstration Data**. No real government seals, emblems, credentials, or claims of official approval/integration are permitted.
- **Consequences:** Ethical, legally safe, and academically credible presentation.

## ADR-005: PostGIS Evaluation with Indexed Haversine Fallback
- **Date:** 2026-12-24 | **Status:** Proposed (to confirm Day 3)
- **Context:** Geospatial queries (duplicate detection, hotspot clustering) are easier with PostGIS, but availability/setup should be verified on the chosen Supabase project before making the schema depend on it.
- **Decision:** Always store `latitude`/`longitude` with numeric bounds and indexes, plus rounded `public_lat`/`public_lng`. Verify PostGIS on Day 3; use `ST_DWithin` only if enabled cleanly, otherwise use bounding-box pre-filter + Haversine distance formula.
- **Consequences:** Zero risk of being blocked by missing database extensions.

## ADR-006: Backend-Enforced RBAC & Separation of Verification Duties
- **Date:** 2026-12-24 | **Status:** Accepted
- **Decision:** Use 8 canonical roles (`public_visitor`, `citizen`, `dept_operator`, `dept_supervisor`, `district_admin`, `state_admin`, `central_admin`, `platform_admin`) enforced in FastAPI after validating Supabase JWT tokens. Enforce separation of duties so operators cannot verify their own uploaded resolution evidence (`verifier_id != evidence.submitted_by`).
- **Consequences:** Prevents UI-bypass vulnerabilities and supports credible accountability workflows.

## ADR-007: Honest Evidence Verification & Audit Logging Positioning
- **Date:** 2026-12-24 | **Status:** Accepted
- **Decision:** Combine before/after photos, SHA-256 integrity hashes, EXIF checks (transparently flagging missing metadata), OpenCV advisory signals, human supervisor review, citizen feedback, and optional community feedback. Do **not** claim uploaded photos or OpenCV alone prove repairs. Store timestamped `audit_logs` in PostgreSQL and do **not** claim blockchain immutability.
- **Consequences:** Technically honest, defensible in academic viva and placement interviews.

## ADR-008: Single `citizen_feedback` Table with `feedback_type`
- **Date:** 2026-12-24 | **Status:** Accepted
- **Context:** Module D requires both original reporter feedback and independent community feedback.
- **Decision:** Store both in `citizen_feedback` distinguished by `feedback_type` (`reporter` | `community`) with unique constraint `(issue_id, user_id, feedback_type)`.
- **Consequences:** Avoids duplicate schema while keeping query semantics explicit.

## ADR-009: Privacy-Safe Public Transparency Coordinates
- **Date:** 2026-12-24 | **Status:** Accepted
- **Decision:** Separate location data into `issue_locations` storing both exact coordinates (authorised staff/reporter only) and rounded `public_lat`/`public_lng` (~110 m grid) for `/api/v1/public/*`. Separate Pydantic response schemas prevent accidental leakage of PII or `is_internal` staff notes.
- **Consequences:** Protects resident privacy while keeping public civic maps genuinely useful.

## ADR-010: Prioritise P0 Core Workflows in 15-Day Schedule
- **Date:** 2026-12-24 | **Status:** Accepted
- **Decision:** Build P0 end-to-end citizen → routing → gov ops → verification → dispute → public transparency flows first, followed by P1 intelligence/OpenCV/i18n/notifications. Defer P2 items (voice-assisted reporting, advanced geographic risk modeling, external SMS/email gateways) past Day 15.
- **Consequences:** Guarantees a working, tested prototype instead of half-finished advanced features.

## ADR-011: Portable SQLAlchemy Models + Authoritative PostgreSQL DDL
- **Date:** 2026-12-24 | **Status:** Accepted
- **Context:** Live Supabase PostgreSQL credentials are not yet configured in this local workspace, but Day 3 schema, constraints, seed counts, and Day 4 auth/RBAC must be genuinely verified rather than left untested.
- **Decision:** Maintain authoritative Supabase PostgreSQL scripts under `backend/database/` (`001_check_postgis.sql`, `002_schema.sql`, `003_rls_policies.sql`, `004_seed_coimbatore.sql`) alongside portable SQLAlchemy 2.0 ORM models (`backend/app/models/entities.py`) and an identical idempotent Python seed loader (`seed_service.py`). Use SQLite strictly as a local offline dev/Pytest fallback when `DATABASE_URL` is blank.
- **Consequences:** Full schema/FK/CHECK/seed/RBAC testing works today while remaining ready to connect live Supabase PostgreSQL cleanly once credentials are provided.

## ADR-012: Real Signed HS256 JWTs for Dev-Only Simulated Demo Login
- **Date:** 2026-12-24 | **Status:** Accepted
- **Context:** Beginners and academic evaluators need to test citizen/government/admin RBAC workflows locally before live Supabase Auth is connected, without introducing insecure "skip auth" bypasses.
- **Decision:** Gate `GET /api/v1/auth/demo-accounts` and `POST /api/v1/auth/demo-token` behind `APP_ENV != production`, `DEMO_AUTH_ENABLED=true`, and `len(DEMO_JWT_SECRET) >= 32` (returning HTTP `404` otherwise). Even in dev mode, issued tokens are real HS256-signed JWTs validated through the exact same `decode_and_verify_jwt` and database RBAC pipeline. Self-registration (`sync-profile`) strictly assigns `citizen` only.
- **Consequences:** Safe demo UX with zero auth bypasses and clean production lockout.

## ADR-013: Keep Extensions Out of `public` Schema & Baseline Without PostGIS
- **Date:** 2026-12-24 | **Status:** Accepted
- **Context:** On Supabase, running PostGIS installation in `public` triggered `ERROR: 42501: must be owner of table spatial_ref_sys` from a Supabase-side `public.rls_auto_enable()` DDL event trigger (confirmed **not** present anywhere in `D:\JanaSetu`). PostGIS check returned `default_version = 3.3.7`, `installed_version = NULL`.
- **Decision:**
  - Do **not** alter `spatial_ref_sys`, extension-owned tables, or ownership/superuser privileges.
  - Keep JanaSetu's Day 3 baseline strictly independent of PostGIS (indexed `NUMERIC(9,6)` lat/lng + Haversine fallback per `ADR-005`).
  - Isolate `pgcrypto` (and optional future PostGIS via Supabase Dashboard) in the `extensions` schema (`WITH SCHEMA extensions`), never `public`.
  - Pin `SET search_path = pg_catalog, public` on `public.set_updated_at()` for Supabase Security Advisor compatibility.
  - Continue using explicit `ALTER TABLE public.<table> ENABLE ROW LEVEL SECURITY;` for only the 27 JanaSetu application tables in `003_rls_policies.sql`.
- **Consequences:** Clean, Supabase-compatible setup with zero privilege escalation and zero impact on application-table RLS security.

## ADR-014: Strict Algorithm-Routed ES256 JWKS & Gated Legacy HS256 JWT Verification
- **Date:** 2026-12-25 | **Status:** Accepted
- **Context:** Live inspection of `JanaSetu-India` Supabase Dashboard showed current active signing key `ECC (P-256)` (`ES256`) and previously used signing key `HS256 (Shared Secret)`. The original Day 4 `security.py` only supported `HS256`.
- **Decision:**
  - Route incoming JWTs strictly by header `alg` with an explicit allowlist (`ES256`, `HS256`); reject `none`, `HS512`, `RS256`, and malformed headers with `401 UNSUPPORTED_ALGORITHM`.
  - **ES256 path (`supabase_es256`):** Verify via `PyJWKClient` against `<SUPABASE_URL>/auth/v1/.well-known/jwks.json` (TTL cache + 30s refresh cooldown + 5s timeout), requiring `kid`, `sub`, `exp`, `iat`, `aud`, `iss`, and `role == "authenticated"`. Fail closed (`503 AUTH_PROVIDER_UNAVAILABLE`) if JWKS cannot be reached. Never fall back to HS256.
  - **Legacy HS256 path (`supabase_hs256_legacy`):** Enabled ONLY when `SUPABASE_ALLOW_LEGACY_HS256=true` AND `SUPABASE_JWT_SECRET` is configured. Never reuses `DEMO_JWT_SECRET`.
  - **Local dev demo path (`demo_local`):** Strictly separated by `iss == "janasetu-local-demo"` and `APP_ENV != "production"`.
  - Keep database-backed RBAC as the sole authority for all 8 roles and permissions.
- **Consequences:** Compatible with modern Supabase ECC (P-256) keys and previously issued HS256 tokens with zero algorithm-confusion or fallback vulnerabilities.

## ADR-015: Day 6 Intelligent Issue Management — Strict Safety Routing (Option A), Pure-Python Duplicate Detection & Priority Formula v2
- **Date:** 2026-12-25 | **Status:** Accepted
- **Context:** During Day 6 architecture audit, three design decisions were finalized:
  1. `find_routing_rule_for_region()` previously fell back to `match_priority DESC` when no exact or wildcard rule matched, which could silently route an unspecified `roads_potholes` report (`None` or `"unknown"`) to `national_highway` (priority `300`).
  2. Duplicate detection needed explainable, dependency-free proximity + text similarity without exposing other citizens' PII or auto-merging reports.
  3. Priority scoring needed to upgrade from `v1` (hardcoded zero duplicate/age points) to the full documented `v2` formula while strictly ignoring unconfirmed duplicate suggestions.
- **Decision:**
  - **Routing Precedence (Option A — Strict Safety):** Walk region ancestors upward (cycle-safe `visited` set, max depth `8`) checking `exact_asset` → `wildcard_region` (`asset_class IS NULL`) → `manual_triage`. Never fall back to an unrelated asset-specific rule by `match_priority DESC`, never add hidden wildcard rules or alter seed data, skip inactive rules/departments, and never expose internal `DepartmentJurisdiction.notes`.
  - **Duplicate Detection:** Reuse `bounding_box()` and `haversine_distance_meters()` (`geo.py`) with `30`-day window, same category, excluding `rejected`/`duplicate`, max `25` candidates, and pure-Python `50/50` Jaccard + TF cosine similarity (`≤ 50 m` & `≥ 0.25` or `≤ 150 m` & `≥ 0.45` → `duplicate_of`; `≤ 150 m` below threshold → `related_to`). Persist only `status='suggested'` relations (`source_issue_id = new`, `related_issue_id = existing`) idempotently; preview via read-only `POST /api/v1/issues/duplicate-check` with zero PII/exact coordinates.
  - **Priority Formula `v2`:** `clamp((base_severity * 15) + (25 if safety_hazard_flag else 0) + min(confirmed_linked_duplicates * 5, 15) + min(age_days * 0.5, 10), 0, 100)` with bands `< 35` (`low`), `35–59.99` (`medium`), `60–79.99` (`high`), `80–100` (`critical`). Only incoming `confirmed` `duplicate_of` rows count (preventing double-counting under `uq_issue_relation`); `suggested`, `dismissed`, and `related_to` contribute `0`.
- **Consequences:** Transparent, deterministic, privacy-safe civic issue management with zero new packages, zero schema changes, and safe manual district triage when jurisdiction rules are ambiguous.

## ADR-016: Citizen Issue Tracking, On-Demand Short-Lived Signed URLs & Strict Internal-Data Stripping
- **Date:** 2026-12-25 | **Status:** Accepted
- **Context:** Citizens need transparent visibility into status progress, private evidence photos, and official updates on `/citizen/issues/:id` without exposing private Storage buckets, raw object paths, staff identities, or internal operational notes.
- **Decision:**
  - **Chronological Timeline (`GET /issues/{id}/timeline`):** Owner-scoped (`404` for non-owners); returns `id`, `from_status`, `to_status`, `public_note`, and `created_at` sorted oldest first. Strictly omits `internal_note` and `changed_by`.
  - **Private Evidence Viewing (`GET /issues/{id}/attachments` + `/{attachment_id}/signed-url`):** Metadata endpoint strips `storage_path` and `storage_bucket` and reports `exif_available` honestly from `exif_metadata.exif_present`. Signed download URLs are generated server-side with `SUPABASE_SERVICE_ROLE_KEY`, clamped to `[60, 300]` seconds (default `300s`), after verifying ownership, attachment parent issue, and expected private bucket. Signed URLs are never logged or stored in `localStorage`/`sessionStorage`; frontend requests them on demand when opening the photo preview.
  - **Public Citizen–Official Messaging (`GET/POST /issues/{id}/messages`):** Strictly filters `is_internal = False` on read. Citizen replies use `extra="forbid"`, trim and cap text to `1–5000` characters, derive `sender_id` exclusively from auth context, force `sender_role_label = "Citizen"` and `is_internal = False`, and write an `audit_logs` record (`issue.citizen_message_sent`, storing length rather than raw message body).
  - **Dashboard RBAC Guard:** Frontend checks `user.permissions.includes('issue:view_own')` before querying `/issues/my` so `platform_admin` visiting `/citizen` sees a clear notice instead of a `403`.
- **Consequences:** Citizens get full, honest transparency over their own reports while keeping private evidence, internal notes, and administrative roles strictly isolated.

## ADR-017: Fail-Closed Government Scope Engine, Canonical State Machine & `platform_admin` Redaction
- **Date:** 2026-12-25 | **Status:** Accepted
- **Context:** Day 8 Task 1 audit revealed a fail-open department filter and missing descendant-region scoping in `GET /api/v1/gov/overview`, plus `platform_admin` holding `issue:view_queue`/`notes:view_internal` in seeded permissions despite being a technical governance role.
- **Decision:**
  - **Fail-closed `scope_service.py`:** Empty or invalid department/region scope ALWAYS evaluates to `false()` (zero rows). `district_admin` and `state_admin` filter by cycle-safe BFS descendant subtrees (`administrative_regions.parent_region_id`), including unassigned manual-triage issues (`current_department_id IS NULL`). Explicit `?department_id=` / `?region_id=` outside caller scope return `403`.
  - **`platform_admin`-only restrictions:** When `platform_admin` holds no operational gov role, `/gov/issues` and `/gov/issues/{id}` redact exact coordinates, addresses, landmarks, ward labels, descriptions, and assigned operator identifiers; `/timeline` strips `internal_note`; `/attachments` and `/signed-url` return `403`; `/status` returns `403`.
  - **Canonical `issue_state_service.py`:** Enforces `MODULE_SPECIFICATIONS.md` transitions verbatim (`409` on invalid jumps), Day 9 evidence/verification gates (`409`), anti-self-verification (`403`), mandatory reason checks (`400`), operator assigned-only transitions (`403`), and atomic `issue_status_history` + `audit_logs` persistence.
- **Consequences:** Strict backend-enforced cross-department and cross-region isolation with zero seed-data or schema modifications.

## ADR-018: Supervisor Workflows, Lossless Priority Override JSON & Staff Message Separation
- **Date:** 2026-12-25 | **Status:** Accepted
- **Context:** Day 8 Task 3 required supervisor assignment/reassignment, duplicate review triggering priority recalculation, manual priority overrides without losing the original calculated score, official public/internal messaging, and scoped analytics — all without modifying the 27-table schema.
- **Decision:**
  - **Lossless Priority Override:** Store overrides inside existing `civic_issues.priority_breakdown` JSON by snapshotting the initial calculated breakdown under `original_calculated` once (never overwritten by repeated overrides) and recording `manual_override` metadata (`override_count`, `score`, `level`, `previous_score`, `reason`, `overridden_by`, `overridden_at`). When a confirmed duplicate triggers `recalculate_issue_priority()` on an already-overridden issue, update only `original_calculated` rather than silently overwriting the supervisor's active override.
  - **Duplicate Review Scope & Conflict Safety:** Require both `issue` and `counterparty` to lie inside the caller's scope (`403` otherwise). Reject re-reviewing non-`suggested` relations with `409 RELATION_ALREADY_REVIEWED`. Only `confirmed` `duplicate_of` triggers canonical priority recalculation.
  - **Official Messaging & Staff Audits:** Derive `sender_id` and `sender_role_label` strictly from authenticated context; gate `is_internal=True` on `notes:view_internal` + operational gov role; store `message_length` (never raw message text) in `audit_logs`.
  - **Analytics & `platform_admin`:** Enforce the exact same `scope_service` filter on `/gov/analytics/summary`, returning empty `operator_workload` for `platform_admin`-only accounts.
- **Consequences:** Complete, auditable, schema-safe supervisor backend ready for Day 8 Task 4 frontend integration.

## ADR-019: Day 9–10 Verification, Feedback, Dispute & Independent Community Feedback Policies
- **Date:** 2026-12-26 | **Status:** Accepted
- **Context:** Implementing Day 9 (resolution evidence, OpenCV advisory checks, independent verification) and Day 10 (reporter feedback, disputes, reopening, community feedback) surfaced three concrete policy clarifications across existing documentation (`REQUIREMENTS.md` vs. `MODULE_SPECIFICATIONS.md`).
- **Decision:**
  - **Advisory-Only OpenCV (`cv_advisory_v1`):** Image sharpness, brightness, contrast/blank flags, and optional resized histogram/diff metrics are strictly informational review signals and never auto-approve, auto-reject, or prove physical repair. Exact SHA-256 reuse flags warn for human review without asserting misconduct or leaking cross-issue references.
  - **Strict Verification Gate Over Shortcut Closure:** Followed `MODULE_SPECIFICATIONS.md` over `REQUIREMENTS.md` `FR-CIT-07` — citizens cannot close issues from `pending_verification` (which would bypass Day 9 independent human verification). Reporter-initiated closure via `transition_issue_status_by_reporter()` is allowed **only** from `resolved -> closed` when `confirm_closure=True` and `is_satisfied` is not `False`.
  - **Independent Community Feedback & History Preservation:** Enforced `403 FORBIDDEN_SELF_COMMUNITY_FEEDBACK` so the original reporter cannot submit `feedback_type='community'` on their own issue; community feedback is read-only regarding issue status, verification, and disputes. Upholding or dismissing a dispute transitions via `issue_state_service` and never deletes or overwrites prior `resolution_evidence` or `verification_records`.
- **Consequences:** Strong separation of duties, consistent state-machine enforcement, zero schema changes, and verified preservation of full audit/evidence history across reopen loops.
