# JanaSetu — API Documentation (`/api/v1`)

Base URL (local dev): `http://127.0.0.1:8000/api/v1`  
Interactive OpenAPI (development only): `http://127.0.0.1:8000/docs`
OpenAPI schema count (verified via `app.main:app.openapi()`): **`68` paths / `76` operations / unique `operationId`s**
Standard error envelope: `{ "error": { "code": "ERROR_CODE", "message": "...", "details": null } }`

> **Production Documentation Behavior (`backend/app/main.py`):** When `settings.is_production` (`APP_ENV=production`), `/docs`, `/redoc`, and `/openapi.json` are disabled (`404`). `GET /api/v1/health` remains available.

All routes below reflect the current `app.main:app` router registrations.

---

## 1. Health

| Method | Path | Auth | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/health` | Public | Returns service status, version, environment, and non-secret boolean integration flags (never exposes secrets or DB URLs). |

## 2. Authentication & Profile

| Method | Path | Auth | Purpose / Payload / Errors |
|---|---|---|---|
| `GET` | `/api/v1/me` | Bearer JWT | Returns `AuthenticatedUserOut` (`id`, `email`, `full_name`, `phone`, `preferred_language`, `roles`, `role_codes`, `permissions`, `auth_source`). Errors: `401`. |
| `PATCH` | `/api/v1/me` | Bearer JWT | Updates current user's `full_name`, `phone`, and/or `preferred_language` (`"en"` \| `"ta"`). Preserves omitted fields; ignores injected protected fields. Errors: `401`, `422`. |
| `POST` | `/api/v1/auth/sync-profile` | Bearer JWT | Upserts verified Supabase Auth user into `users` & `user_profiles`. Self-signup **always** assigns `citizen` role only. Errors: `400`, `401`. |
| `GET` | `/api/v1/auth/demo-accounts` | Public (Dev Only) | Lists simulated demo accounts. Returns `404` when `APP_ENV=production` or `DEMO_AUTH_ENABLED=false`. |
| `POST` | `/api/v1/auth/demo-token` | Public (Dev Only) | Body: `{ "email": "..." }`. Issues signed local HS256 dev JWT. Returns `404` in production. |

## 3. Public Taxonomy & Directory

| Method | Path | Auth | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/government-levels` | Public | Lists government levels (includes `name_en`, `name_ta`). |
| `GET` | `/api/v1/regions` | Public | Lists administrative regions (`parent_region_id`, `region_type`, `name_en`, `name_ta`). |
| `GET` | `/api/v1/departments` | Public | Lists simulated departments (`sla_target_hours`, `name_en`, `name_ta`). |
| `GET` | `/api/v1/categories` | Public | Lists issue categories (`base_severity`, `default_sla_hours`, `name_en`, `name_ta`). |
| `GET` | `/api/v1/public/projects` | Public | Lists source-attributed simulated public civic projects. |

## 4. Public Transparency (Zero-PII)

Strictly scoped to `CivicIssue.is_public == True`. Never returns emails, phones, names, IDs, exact coordinates, raw addresses, titles, descriptions, internal notes, raw comments, or storage paths.

| Method | Path | Query Params | Response / Errors |
|---|---|---|---|
| `GET` | `/api/v1/public/stats` | — | Aggregate totals, status/priority/category counts, `data_notice`. |
| `GET` | `/api/v1/public/map` | `category_code`, `status`, `region_code`, `limit` (`1–500`) | Rounded `public_lat`/`public_lng` (~110 m grid) map points. Errors: `422`. |
| `GET` | `/api/v1/public/issues` | `category_code`, `status`, `region_code`, `department_code`, `limit` (`1–100`), `offset` (`>=0`) | Paginated anonymised summaries with latest verification outcome & community-only feedback totals. Errors: `422`. |
| `GET` | `/api/v1/public/issues/{issue_id}` | — | Single anonymised public issue with timeline dates & feedback totals. Errors: `404` (private/missing), `422`. |
| `GET` | `/api/v1/public/departments/summary` | — | Department volume, resolved/closed counts, average resolution hours. |

## 5. Protected Portal Overviews

| Method | Path | Auth / Roles | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/citizen/overview` | `citizen`, `platform_admin` | Personal report count, unread notifications count, permissions. |
| `GET` | `/api/v1/gov/overview` | Operational gov roles, `platform_admin` | Scoped queue counts & workload summary. |
| `GET` | `/api/v1/admin/overview` | `district_admin`, `state_admin`, `central_admin`, `platform_admin` | Admin oversight counts. |

## 6. Citizen Issues, Tracking, Evidence, Messaging & Feedback

All owner-scoped endpoints verify `reporter_id == current_user.user_id` and return unified `404` for non-owned or nonexistent IDs.

| Method | Path | Permission | Purpose / Notes |
|---|---|---|---|
| `POST` | `/api/v1/routing/preview` | `issue:create` | Read-only department routing preview (`exact_asset` → `wildcard_region` → `manual_triage`). |
| `POST` | `/api/v1/issues/duplicate-check` | `issue:create` | Read-only duplicate/related candidate check (30-day window, max 25, privacy-safe). |
| `POST` | `/api/v1/issues` | `issue:create` | Creates issue, computes routing/priority v2/duplicate suggestions, emits `issue_created` notification atomically. Returns `201`. |
| `GET` | `/api/v1/issues/my` | `issue:view_own` | Paginated issues owned by caller (`limit`, `offset`). |
| `GET` | `/api/v1/issues/{issue_id}` | `issue:view_own` | Full citizen-safe issue detail (owner only). |
| `GET` | `/api/v1/issues/{issue_id}/timeline` | `issue:view_own` | Chronological status history omitting `internal_note`. |
| `POST` | `/api/v1/issues/{issue_id}/attachments` | `issue:create` | Multipart image upload (JPEG/PNG/WebP, max 5 MB, Pillow decode, SHA-256, private bucket). Returns `201`, `400`, `413`. |
| `GET` | `/api/v1/issues/{issue_id}/attachments` | `issue:view_own` | Citizen-safe attachment metadata (no storage path). |
| `GET` | `/api/v1/issues/{issue_id}/attachments/{attachment_id}/signed-url` | `issue:view_own` | Short-lived signed URL (clamped `60–300 s`). |
| `GET` | `/api/v1/issues/{issue_id}/messages` | `issue:view_own` | Public messages only (`is_internal=False`). |
| `POST` | `/api/v1/issues/{issue_id}/messages` | `issue:view_own` | Sends public citizen message; emits `public_message` notification to assigned operator. Returns `201`. |
| `POST` | `/api/v1/issues/{issue_id}/feedback` | `issue:feedback` | Reporter feedback (`resolved`/`closed`); optional `confirm_closure=true` closes `resolved` issue. Returns `201`, `409`. |
| `GET` | `/api/v1/issues/{issue_id}/feedback` | `issue:view_own` | Lists reporter's own feedback. |
| `POST` | `/api/v1/issues/{issue_id}/community-feedback` | `issue:feedback` | Non-reporter feedback on public `resolved`/`closed` issue. Blocks original reporter (`403 FORBIDDEN_SELF_COMMUNITY_FEEDBACK`). Returns `201`, `409`. |
| `GET` | `/api/v1/issues/{issue_id}/community-feedback` | `issue:feedback` | Privacy-safe community feedback list & summary aggregates. |
| `POST` | `/api/v1/issues/{issue_id}/disputes` | `issue:feedback` | Raises dispute on `pending_verification`/`resolved` issue (`409 ACTIVE_DISPUTE_EXISTS`); notifies scoped reviewers. Returns `201`. |
| `GET` | `/api/v1/issues/{issue_id}/disputes` | `issue:view_own` | Lists citizen-safe dispute history. |

## 7. Government Operations, Evidence & Verification

All endpoints enforce fail-closed `scope_service.py` isolation. `platform_admin`-only accounts receive redacted details and `403` on private evidence/disputes/status mutations.

| Method | Path | Permission / Guard | Purpose / Notes |
|---|---|---|---|
| `GET` | `/api/v1/gov/issues` | `issue:view_queue` | Scoped paginated issue queue with filters (`status`, `priority_level`, `department_id`, `region_id`, `assigned_to_me`, `q`). |
| `GET` | `/api/v1/gov/issues/{issue_id}` | `issue:view_queue` | Scoped issue detail (redacted for `platform_admin`-only). |
| `POST` | `/api/v1/gov/issues/{issue_id}/assign` | `issue:assign` (supervisor/admin) | Assigns/reassigns department or operator; emits `issue_assigned` notification on actual change. |
| `POST` | `/api/v1/gov/issues/{issue_id}/status` | `issue:update_status` | Canonical state transition (`409` invalid jump, `403` unauthorized role/self-verify, evidence gate). |
| `GET` | `/api/v1/gov/issues/{issue_id}/timeline` | `issue:view_queue` | Timeline (`internal_note` included only with `notes:view_internal`). |
| `GET` | `/api/v1/gov/issues/{issue_id}/attachments` | `issue:view_queue` | Before-photo metadata (blocked `403` for `platform_admin`-only). |
| `GET` | `/api/v1/gov/issues/{issue_id}/attachments/{attachment_id}/signed-url` | `issue:view_queue` | Signed download URL (max 300 s; blocked `403` for `platform_admin`-only). |
| `GET` | `/api/v1/gov/issues/{issue_id}/messages` | `issue:view_queue` | Public messages + internal notes only with `notes:view_internal`. |
| `POST` | `/api/v1/gov/issues/{issue_id}/messages` | `issue:view_queue` | Posts public reply (`public_message` notif) or internal note (`0` notifs). |
| `GET` | `/api/v1/gov/issues/{issue_id}/relations` | `issue:view_queue` | Lists duplicate/related links in caller scope. |
| `POST` | `/api/v1/gov/issues/{issue_id}/relations/{relation_id}/review` | supervisor/admin | Confirms/dismisses suggested link; confirmed `duplicate_of` triggers canonical priority v2 recalculation. |
| `POST` | `/api/v1/gov/issues/{issue_id}/priority-override` | supervisor/admin | Overrides priority while preserving `original_calculated` JSON snapshot. |
| `GET` | `/api/v1/gov/departments` | `issue:assign` | Scoped assignable departments lookup. |
| `GET` | `/api/v1/gov/staff/operators` | `issue:assign` | Privacy-safe active assignable operators lookup (no email/phone). |
| `GET` | `/api/v1/gov/analytics/summary` | `analytics:view_scoped` | Scoped workload & category summary. |
| `POST` | `/api/v1/gov/issues/{issue_id}/evidence` | `evidence:submit` | Uploads private resolution evidence + SHA-256 reuse check + OpenCV `cv_advisory_v1`. Notifies scoped reviewers. Returns `201`. |
| `GET` | `/api/v1/gov/issues/{issue_id}/evidence` | `issue:view_queue` | Lists resolution evidence metadata (blocked `403` for `platform_admin`-only). |
| `GET` | `/api/v1/gov/issues/{issue_id}/evidence/{evidence_id}/signed-url` | `issue:view_queue` | Short-lived signed URL (max 300 s; blocked `403` for `platform_admin`-only). |
| `POST` | `/api/v1/gov/issues/{issue_id}/verify` | `verification:approve` | Independent human verification (`403 FORBIDDEN_SELF_VERIFICATION`). Transitions issue atomically & notifies reporter + submitter. |
| `GET` | `/api/v1/gov/issues/{issue_id}/verifications` | `issue:view_queue` | Lists verification history (blocked `403` for `platform_admin`-only). |
| `GET` | `/api/v1/gov/disputes` | `issue:view_queue` | Scoped dispute queue (blocked `403` for `platform_admin`-only). |
| `GET` | `/api/v1/gov/issues/{issue_id}/disputes` | `issue:view_queue` | Scoped dispute list for one issue. |
| `POST` | `/api/v1/gov/issues/{issue_id}/disputes/{dispute_id}/review` | `issue:reopen` | Records `under_review`, `upheld_reopened` (`reopened`), or `dismissed` (`closed`). Preserves prior evidence & verification history. |

## 8. Admin Oversight & Civic Intelligence

| Method | Path | Auth / Permission | Purpose / Params |
|---|---|---|---|
| `GET` | `/api/v1/admin/audit-logs` | `audit:view_scoped` | Paginated, redacted, scoped audit logs (`page`, `page_size<=100`, `action`, `entity_type`, `entity_id`, `date_from`, `date_to`). Omits `actor_id` & `request_id`. |
| `GET` | `/api/v1/admin/jurisdictions` | Admin roles only | Read-only jurisdiction routing rules (internal `notes` omitted; `POST`/`DELETE` return `405`). |
| `GET` | `/api/v1/gov/intelligence/summary` | `analytics:view_scoped` | Scoped KPIs, rates, trends, breakdowns (nulls when empty). |
| `GET` | `/api/v1/gov/intelligence/recurring` | `analytics:view_scoped` | Deterministic recurring detection (`window_days 1–365`, `min_issues 2–50`) + rule-based recommendations. |
| `GET` | `/api/v1/gov/intelligence/hotspots` | `analytics:view_scoped` | Observed counts (`period_days 1–365`; `is_predictive_risk_score: false`). |
| `GET` | `/api/v1/gov/intelligence/assets` | `analytics:view_scoped` | Scoped infrastructure assets with safe public & recurring counts. |

## 9. In-App Notifications

Strictly scoped to `Notification.user_id == current_user.user_id`. Response DTO omits `user_id`.

| Method | Path | Auth | Purpose / Params |
|---|---|---|---|
| `GET` | `/api/v1/notifications` | Bearer JWT | Paginated feed (`limit 1–100`, `offset>=0`, `unread_only`). Newest first. |
| `GET` | `/api/v1/notifications/unread-count` | Bearer JWT | Single SQL `COUNT` returning `{ "unread_count": int }`. |
| `POST` | `/api/v1/notifications/{notification_id}/read` | Bearer JWT | Idempotently marks owned notification read (`404` if non-owned/missing). |
| `POST` | `/api/v1/notifications/read-all` | Bearer JWT | Atomically marks all caller's unread notifications read; returns `{ "updated_count": int }`. |

## 10. AI Modules (Modules 15–18) — Read-Only & Advisory

All four AI endpoints enforce independent per-user in-memory sliding-window rate limits (`SlidingWindowRateLimiter`, returning `429 RATE_LIMITED` with `Retry-After` header and `details.retry_after_seconds`) and safely fall back to deterministic responses when AI is disabled or `GEMINI_API_KEY` is absent. None of these endpoints perform database writes.

### Module 15 — AI Smart Civic Assistant (`backend/app/api/v1/assistant.py`)

| Method | Path | Auth | Rate-Limit Scope | Notes |
|---|---|---|---|---|
| `POST` | `/api/v1/ai/assistant/chat` | Bearer JWT (`get_current_user`, any authenticated role) | `assistant` | No database session attached. |

- **Request (`AssistantChatRequest`, `extra="forbid"`):** `message` (`1–1000` chars, non-blank), `history` (max `6` turns of `{ role: "user"|"assistant", content: 1..1000 chars }`), `language` (`"en" | "ta"`, default `"en"`).
- **Response (`AssistantChatResponse`):** `reply`, `language`, `is_advisory`, `source_mode` (`"llm" | "knowledge_base_fallback"`), `fallback_reason`, `sources` (`[{ id, title }]`), `model`, `disclaimer`.
- **Errors:** `401`, `422`, `429`.

### Module 16 — AI Complaint Analysis (`backend/app/api/v1/complaint_analyzer.py`)

| Method | Path | Permission | Rate-Limit Scope | Notes |
|---|---|---|---|---|
| `POST` | `/api/v1/ai/complaints/analyze` | `issue:create` (citizen role only) | `complaint_analyzer` | Read-only pre-submission analysis; never creates issues or sends private `address_text`/exact GPS to Gemini. |

- **Request (`ComplaintAnalysisRequest`, `extra="forbid"`):** `title` (optional, `<=160`), `description` (`15–3000`, non-blank), `language` (`"en"|"ta"`), `region_id` (optional UUID), paired WGS-84 `latitude`/`longitude` (optional, both required together), `landmark_text` (`<=160`), `address_text` (`<=255`), `has_photo` (`bool`), `selected_category_id` (optional UUID), `selected_asset_class_hint` (`AssetClassHint`), `selected_safety_hazard_flag` (`bool`).
- **Response (`ComplaintAnalysisResponse`):** `summary`, `recommended_category`, `recommended_asset_class`, `severity_assessment`, `priority_recommendation`, `department_recommendation`, `missing_information`, `duplicate_warning`, `language`, `is_advisory`, `read_only`, `source_mode` (`"llm" | "rule_based_fallback"`), `fallback_reason`, `model`, `disclaimer`.
- **Errors:** `401`, `403`, `422`, `429`.

### Module 17 — AI Visual Civic Issue Detection (`backend/app/api/v1/visual_analyzer.py`)

| Method | Path | Permission | Rate-Limit Scope | Notes |
|---|---|---|---|---|
| `POST` | `/api/v1/ai/visual/analyze` | `issue:create` (citizen role only) | `visual_analyzer` | `multipart/form-data`; bounded read (`max_upload_mb + 1`, default `5 MB`), guaranteed `file.close()`, in-memory EXIF/GPS stripping, zero disk/Storage writes. |

- **Form Fields:** `file` (required JPEG/PNG/WebP image), `language` (`"en"|"ta"`, default `"en"`), `context_note` (optional, `<=300` chars).
- **Response (`VisualAnalysisResponse`, `extra="forbid"`):** `visual_summary`, `is_civic_issue_detected`, `detected_issue_label`, `recommended_category` (nullable), `recommended_asset_class` (nullable), `visual_observations`, `severity_observations`, `suggested_safety_hazard_flag`, `confidence` (`0.0–1.0` advisory estimate, nullable), `image_quality` (`status`, `blur_advisory`, `brightness_advisory`, `low_contrast_detected`, `blank_image_suspected`, `width_px`, `height_px`, `warnings`), `missing_information`, `manual_review_recommended`, `manual_review_reason`, `language`, `is_advisory: true`, `read_only: true`, `source_mode` (`"llm" | "rule_based_fallback"`), `fallback_reason`, `model`, `disclaimer`.
- **Errors:** `400` (unsupported/corrupted image), `401`, `403`, `413` (`FILE_TOO_LARGE`), `422`, `429`.

### Module 18 — AI Civic Prediction & Hotspot Intelligence (`backend/app/api/v1/prediction.py`)

| Method | Path | Permission | Rate-Limit Scope | Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/gov/intelligence/predictions/overview` | `analytics:view_scoped` | None (deterministic SQL aggregation) | Query params: `window_days` (`28–112`, default `56`), `forecast_days` (`7–90`, default `30`). Fail-closed scoping; `platform_admin` redaction flag preserved. |
| `POST` | `/api/v1/gov/intelligence/predictions/explain` | `analytics:view_scoped` | `civic_prediction` | Body (`PredictionExplainRequest`, `extra="forbid"`): `language` (`"en"|"ta"`), `window_days` (`28–112`), `forecast_days` (`7–90`). Sends anonymized aggregate stats only. |

- **Overview Response (`PredictionOverviewOut`, `extra="forbid"`):** `window_days`, `forecast_days`, `is_advisory: true`, `read_only: true`, `methodology_version: "civic_prediction_v1"`, `data_sufficiency`, `is_platform_admin_redacted`, `weekly_trends`, `volume_projection` (`projected_next_period` is `null` when `insufficient_data`), `hotspot_risks`, `category_risks`, `asset_watchlist` (no coordinates), `preventive_priorities`, `heuristic_weights_documented`, `is_simulated_data_notice`, `correlation_notice`, `disclaimer`.
- **Explain Response (`PredictionNarrativeOut`, `extra="forbid"`):** `is_advisory: true`, `read_only: true`, `methodology_version`, `data_sufficiency`, `language`, `summary`, `key_observations`, `recommended_focus`, `source_mode` (`"llm" | "rule_based_fallback"`), `fallback_reason`, `model`, `is_simulated_data_notice`, `correlation_notice`, `disclaimer`.
- **Errors:** `401`, `403`, `422`, `429` (`/explain` only).
