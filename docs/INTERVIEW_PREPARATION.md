# JanaSetu — Technical Interview Preparation (36 Q&As)

Every answer below reflects the **actual verified implementation** in `D:\JanaSetu`.

---

### Architecture & Design

**1. Why did you choose a modular monolith over microservices?**  
For a civic platform built by a beginner/small team with strict transactional guarantees (e.g., creating an issue + location + status history + audit log + notification atomically), a 4-layer modular monolith (`api/v1` → `services` → `repositories` → `models`) gives clean separation of concerns without distributed-transaction or deployment overhead.

**2. What are the four backend layers and their responsibilities?**  
`api/v1` handles HTTP routing, auth dependencies, and Pydantic validation; `services` implements domain rules (routing, priority, state machine, scoping, CV advisory); `repositories` runs parameterized SQLAlchemy queries; `models/entities.py` defines the 27 portable ORM tables.

**3. How do you ensure database portability between PostgreSQL (Supabase) and SQLite (tests)?**  
Standard SQLAlchemy 2.0 column types, pure-Python bounding-box + Haversine geo utilities instead of requiring PostGIS, SQLite `PRAGMA foreign_keys=ON` listener on connect, and zero Postgres-specific raw SQL in core workflows.

**4. Why is `transaction atomicity` important in your notification integration?**  
Every workflow calls `notification_service.create_notification(..., commit=False)` strictly before the caller's single `db.commit()`. If writing the issue, assignment, or evidence fails, `db.rollback()` removes both the business change and the notification so users never receive ghost alerts.

### React, TypeScript & Frontend

**5. Why did you use native `fetch()` instead of Axios?**  
A small typed wrapper (`frontend/src/services/api.ts`) handles base URLs, Bearer JWT injection via `registerAccessTokenGetter`, FormData multipart boundaries, and unified `ApiClientError` envelopes with zero extra bundle weight.

**6. How does your React Context hierarchy avoid unnecessary coupling?**  
`AuthProvider` owns session/profile; `LanguageProvider` reads `user.preferred_language` from `AuthProvider`; `NotificationProvider` fetches unread counts only when `isAuthenticated`; `BrowserRouter` wraps routes. Each context has a single responsibility.

**7. How did you prevent horizontal overflow when switching to Tamil (`ta`)?**  
Tamil labels are wider than English (`வெளிப்படைத்தன்மை`). Playwright caught a real `1336px` overflow on `1280px` desktop; we tightened header padding/font sizing (`text-xs xl:text-sm`, `px-2 xl:px-3`, `whitespace-nowrap`, user pill `hidden xl:inline-flex`), moved the tablet nav breakpoint to `lg:`, and wrapped all 10 tables in `overflow-x-auto`.

**8. How does your custom i18n handle race conditions between visitor `localStorage` and login?**  
`LanguageContext` waits until `AuthContext.loading === false`. On visitor→authenticated transition or account switch, it loads the backend `user.preferred_language` as authoritative without issuing a `PATCH`, so an old visitor preference never overwrites a user's saved account setting.

**9. How do you prevent XSS in Leaflet map popups and notification cards?**  
Notifications render ordinary escaped React text (never `dangerouslySetInnerHTML`). `PublicMapPage.tsx` builds Leaflet popups with safe DOM nodes (`marker.bindPopup(popupEl)`) rather than interpolating API strings into raw HTML.

### FastAPI & Python

**10. How does FastAPI standardize error responses without leaking stack traces?**  
`app/core/errors.py` registers handlers for `AppError`, `StarletteHTTPException`, `RequestValidationError`, and unexpected `Exception`. Unexpected exceptions log full tracebacks strictly server-side and return a generic `500` JSON envelope.

**11. Why did you register a handler for `StarletteHTTPException` in addition to `AppError`?**  
Router-level `404`/`405` errors are raised by Starlette before reaching `fastapi.HTTPException`, so registering `StarletteHTTPException` guarantees every error follows the same `{ "error": { "code", "message", "details" } }` envelope.

**12. How do you protect file uploads from memory exhaustion?**  
FastAPI endpoints perform a bounded stream read (`await file.read(max_bytes + 1)`) enforcing the 5 MB limit before decoding with Pillow.

### PostgreSQL & Supabase

**13. Why did enabling PostGIS in `public` cause a `42501` error on Supabase, and how did you fix it?**  
Supabase's project-level `rls_auto_enable()` event trigger tried to enable RLS on extension-owned `public.spatial_ref_sys`. We moved `pgcrypto` to schema `extensions`, pinned `search_path = pg_catalog, public` on `set_updated_at()`, kept `003_rls_policies.sql` explicit for only our 27 tables, and used Haversine fallback.

**14. How does Row Level Security complement backend RBAC?**  
All 27 tables enable RLS. Six public taxonomy/project tables allow read-only access, profiles/notifications allow self-access, and all private operational tables default-deny direct browser anon-key access — forcing all writes and sensitive reads through FastAPI.

**15. How does the production `DATABASE_URL` fail-fast guard work?**  
In `app/core/database.py`, `init_engine()` raises `RuntimeError` whenever `APP_ENV=production` and `DATABASE_URL` is missing, empty, or starts with `sqlite`, preventing silent fallback to a local file database in production.

### Authentication, JWT & RBAC

**16. How do you handle Supabase's active ES256 signing key alongside legacy HS256 tokens?**  
`security.py` performs strict algorithm-routed verification (no fallback/confusion): `ES256` goes to `PyJWKClient` (`/.well-known/jwks.json`, `kid` required, issuer/audience/role checks); `HS256` local demo requires `APP_ENV != "production"` + `DEMO_AUTH_ENABLED=true` + `DEMO_JWT_SECRET`; other `HS256` tokens require `SUPABASE_ALLOW_LEGACY_HS256=true` + `SUPABASE_JWT_SECRET`.

**17. How do you stop users from granting themselves admin roles during signup?**  
`POST /api/v1/auth/sync-profile` ignores any role fields and unconditionally assigns only the `citizen` role on self-registration.

**18. Why does the backend return `404` instead of `403` for non-owned citizen resources?**  
Unified `404 NOT_FOUND` prevents issue/notification enumeration (attackers cannot probe whether a UUID exists under another citizen's account).

**19. What is special about the `platform_admin` role?**  
It is technical governance only. When `platform_admin` holds no operational government role, `scope_service.py` redacts exact addresses/coordinates/descriptions and blocks private evidence photos, dispute queues, and status updates (`403`).

**20. How does `scope_service.py` enforce fail-closed authorization?**  
If a `dept_operator`/`dept_supervisor` lacks `department_id` or a `district_admin`/`state_admin` lacks `region_id`, the generated SQL filter evaluates to `false()` (zero rows) rather than granting unrestricted access.

### Uploads, Verification & Routing

**21. How do you validate uploaded evidence images beyond MIME headers?**  
`file_validation.py` checks extension, declared MIME type, bounded 5 MB size, actual image decoding with Pillow (catching corrupted or spoofed files), dimensions/decompression-bomb limits, and computes SHA-256 from original bytes.

**22. How do you handle Storage failures when database persistence fails?**  
If committing `issue_attachments` or `resolution_evidence` fails after uploading to private Storage, the `except` block rolls back the DB transaction and runs best-effort `delete_private_object()` to avoid orphaned files.

**23. What does OpenCV (`cv_advisory_v1`) check, and why is it labelled advisory?**  
Using `opencv-python-headless`, it computes Laplacian sharpness, luminance/brightness, contrast/blank flags, and optional resized `256x256` 64-bin histogram correlation / grayscale difference. It cannot detect staged photos or guarantee real-world structural quality, so human supervisor approval is always required.

**24. How is separation of duties enforced on verification and community feedback?**  
`verification_service.py` enforces `current_user.user_id != evidence.submitted_by` (`403 FORBIDDEN_SELF_VERIFICATION`). `feedback_dispute_service.py` blocks the original reporter from submitting `feedback_type='community'` (`403 FORBIDDEN_SELF_COMMUNITY_FEEDBACK`).

**25. Explain the Option A department routing precedence.**  
Walking ancestor regions up to depth 8 (with cycle protection): (1) `exact_asset` match on active rule, (2) `wildcard_region` (`asset_class IS NULL`), (3) `manual_triage` (`current_department_id = None`). Unknown/unsupported asset hints never fall back to an unrelated asset-specific rule (preventing e.g. a local pothole from routing to national highways).

### Civic Intelligence & Notifications

**26. How does priority formula `v2` work?**  
`clamp((base_severity * 15) + safety_hazard_points + duplicate_points + age_points, 0, 100)` where safety hazard adds `25`, only *confirmed* incoming duplicates add `min(count * 5, 15)` (suggested/dismissed add `0`), and age adds `min(age_days * 0.5, 10)`. Manual overrides snapshot the original breakdown under `original_calculated`.

**27. How does recurring issue detection work without machine learning?**  
`intelligence_service.py` groups issues within a configurable window (`1–365` days, default `60`) by same category + linked `asset_id` OR rounded ~110 m grid cell (`>= min_issues`). Clusters trigger deterministic rule-based preventive recommendations; hotspots are strictly observed counts (`is_predictive_risk_score: false`).

**28. How do notifications avoid cross-department spam on evidence or disputes?**  
`resolve_scoped_reviewer_ids()` selects only active `dept_supervisor` users matching the issue's exact `department_id` and ancestor/equal `region_id` (falling back to active `district_admin`/`state_admin` in ancestor regions *only* for manual-triage issues where `department_id IS NULL`).

### Testing & Deployment

**29. How are your backend Pytest tests isolated from live Supabase?**
`conftest.py` creates a fresh temporary SQLite DB per test, generates throwaway EC P-256 and HS256 test keys, mocks `PyJWKClient`, and monkeypatches `storage_service` and Gemini calls — zero external network calls or live DB writes.

**30. How do your Playwright E2E tests stay safe from production data?**
`backend/tests/e2e_server.py` runs strictly on `127.0.0.1:8001` with a fresh temp SQLite DB, empty Supabase vars, offline demo secret, and an in-memory Storage mock, paired with a dedicated Vite server on `127.0.0.1:4173`.

**31. What real bug did Playwright catch that static inspection missed?**
Playwright caught a real horizontal overflow at `1280px` desktop when Tamil was active on `/notifications` (`scrollWidth=1336 > clientWidth=1280`), plus timing-dependent strict-mode selector collisions once async dashboard/timeline/dialog components rendered.

**32. What remains before going live on Vercel and Render?**
Creating the Render Web Service (`backend/render.yaml`) and Vercel project (`frontend/vercel.json`), configuring manual `sync: false` secrets (including optional `GEMINI_API_KEY`) & exact HTTPS `CORS_ORIGINS`, updating Supabase Auth Redirect URLs, adding distributed/global HTTP rate limiting, running `pip-audit`, and reviewing the `react-router-dom` `6.x` → `7.x` upgrade.

### AI Modules (15–18) & Unified AI Dashboard

**33. Why do Modules 15–18 share `llm_provider.py` and `ai_safety.py`?**
Centralizing Gemini Interactions API calls, secret scrubbing, prompt-delimiter sanitization, and `SlidingWindowRateLimiter` avoids duplicating security controls while giving each endpoint its own independent per-user rate-limit bucket (`assistant`, `complaint_analyzer`, `visual_analyzer`, `civic_prediction`).

**34. How do you ensure AI features stay safe when Gemini is unavailable or unconfigured?**
Each module checks `AI_ENABLED` and `GEMINI_API_KEY` and catches timeouts/provider errors to return an honest deterministic fallback (`knowledge_base_fallback` or `rule_based_fallback`) with `model: null` and a safe `fallback_reason` code — never exposing keys or pretending AI succeeded.

**35. How does Module 17 protect user privacy when inspecting uploaded photographs?**
It checks `issue:create`, performs a bounded stream read (`max_upload_mb + 1`, default `5 MB`), closes uploads in a `finally` block, strips EXIF/GPS metadata in memory via Pillow, runs advisory OpenCV quality checks, and performs zero disk writes, zero Storage uploads, and zero DB writes.

**36. Why does the Unified AI Dashboard (`/gov/ai`) show Modules 16–17 as informational cards instead of mounting their forms?**
In JanaSetu's database-backed RBAC, `issue:create` is granted exclusively to `citizen`. Mounting live M16/M17 forms on a government portal would trigger `403` errors or tempt weakening RBAC; `/gov/ai` preserves real authorization boundaries while giving staff access to M15 (all gov roles) and M18 (`analytics:view_scoped` only).
