# DEVELOPMENT ROADMAP — JANASETU (जनसेतु)

This is a **realistic, prioritised 15-day prototype schedule** designed to deliver a secure, genuinely working, end-to-end demonstrable JanaSetu platform for Coimbatore, Tamil Nadu.

> **Beginner Rule:** Do not rush to build all 7 modules at once. Complete **P0 end-to-end workflows first**, verify each day's output with real tests, and only then layer on P1 intelligence and polish.

---

## 15-Day Execution Schedule

| Day | Phase Title | Priority | Core Deliverables | Verification Gate |
| :---: | :--- | :---: | :--- | :--- |
| **Day 1** | **Project Foundation & Blueprint** | P0 | Inspect workspace; create all 9 root documentation files; align scope, roles, schema, architecture & rules. | `VERIFIED` — All 9 `.md` files present & consistent. |
| **Day 2** | **Project Structure & App Initialisation** | P0 | Create `frontend/` (React, TS, Vite, Tailwind, landing page, routing, reusable UI, dashboards) and `backend/` (venv, FastAPI, `/api/v1/health`, config, pytest starter), `.gitignore`, `README.md`. | `COMPLETED` — Both servers verified live; `npm run build` & Pytest pass. |
| **Day 3** | **Database Schema, Supabase & Seed Data** | P0 | Configure Supabase project; check PostGIS availability; create SQL schema for 24 entities + join tables; enable baseline RLS; seed simulated Coimbatore hierarchy, departments, routing rules, categories & sample assets. | `VERIFIED LIVE` — All 27 tables, 27 RLS flags, 9 policies, 63 FKs, 71 indexes, and 14/14 seed counts verified in `JanaSetu-India`. `pgcrypto` in `extensions`; Haversine fallback active. |
| **Day 4** | **Authentication, RBAC & Protected Routes** | P0 | Integrate Supabase Auth on frontend; JWT verification & RBAC dependencies in FastAPI; user profile sync; demo login helper (labelled simulated); route guards for Citizen/Gov/Admin views. | `VERIFIED LIVE` — Live ES256 JWKS (`200 OK`), real Supabase login, `sync-profile` → `/me`, citizen dashboard, and session persistence verified. |
| **Day 5** | **Citizen Portal – Issue Reporting & Uploads** | P0 | Build `/citizen/report` with category selector, Leaflet Coimbatore map pin, landmark/address, safe photo upload (MIME/size/decode check + SHA-256 + private Supabase Storage), issue creation API. | `VERIFIED LIVE` — Tasks 1–3 complete (`44 passed` Pytest, `npm run build` pass, 2 live issues + 1 private JPEG attachment verified in `JanaSetu-India`). |
| **Day 6** | **Intelligent Issue Management (Routing, Duplicates & Priority)** | P0 | Implement `routing_service.py` (jurisdiction rules: local vs. state vs. central), `duplicate_service.py` (category + radius + text similarity), and `priority_service.py` (explainable score breakdown). Wire into submission flow. | `VERIFIED` — Tasks 1–4 complete (`ADR-015` Option A strict-safety routing, pure-Python duplicate detection + `/issues/duplicate-check`, priority `v2`, `/routing/preview`, `77 passed` Pytest, `npm run build` pass, read-only live HTTP verified). |
| **Day 7** | **Citizen Dashboard, Tracking & Communication** | P0 | Build `/citizen` dashboard and `/citizen/issues/:id` with live status timeline, routing explanation, before-photo viewer (signed URL), and citizen-official message thread. | `VERIFIED` — Tasks 1–4 complete (`82 passed` Pytest, `typecheck` & `build` pass, live read-only DB + 300s Supabase signed-URL + HTTP `401`/`404`/`422` checks verified; manual browser preview ready). |
| **Day 8** | **Government Operations Portal** | P0 | Build `/gov` dashboard, `/gov/queue` filters, `/gov/issues/:id` workspace, assign/reassign with reason, internal notes, valid status state-machine enforcement, and operator workload summary. | `VERIFIED` — Tasks 1–5 complete (`ADR-017`/`ADR-018`, 15 `/api/v1/gov/*` routes, `/gov`, `/gov/queue`, `/gov/analytics`, `/gov/issues/:id`, `91 passed` Pytest, `typecheck` & `build` pass, live GET-only RBAC & `platform_admin` redaction verified). |
| **Day 9** | **Verification & Accountability – Evidence & OpenCV** | P0/P1 | Build resolution evidence upload (`resolution_evidence`), SHA-256 reuse check, EXIF metadata check, OpenCV advisory quality/similarity signals, side-by-side viewer, and supervisor verification gate (no self-verify). | `VERIFIED` — Tasks 1–5 complete (`107 passed` Pytest at completion, `typecheck` & `build` pass, routes live in `/openapi.json`). |
| **Day 10** | **Feedback, Disputes & Reopening** | P0/P1 | Implement reporter feedback (`closed` flow), dispute creation (`disputed`), supervisor reopen workflow (`reopened`), plus P1 independent community feedback on public resolved issues. | `VERIFIED` — Tasks 1–3 + Finalization complete (full `dispute → reopen → re-verify` loop preserves history, `114 passed` Pytest, `typecheck` & `build` pass, live OpenAPI verified). |
| **Day 11** | **Public Transparency Portal** | P0/P1 | Build `/transparency`, `/transparency/map` (Leaflet rounded coords), department activity summary, and `/transparency/projects` with source attribution & simulated badges. | `VERIFIED` — Tasks 1–2 + Finalization complete (zero-PII `/api/v1/public/*` live checks `leaked_keys=[]` & `unrounded_coords=0`, `115 passed` Pytest, `typecheck` & `build` pass). |
| **Day 12** | **Civic Intelligence & Admin Console** | P1 | Build `/admin` oversight (audit log viewer, jurisdiction rule list) + `/gov/intelligence` (recurring issue detection, hotspot summary, rule-based preventive maintenance recommendations, Recharts analytics). | `VERIFIED` — Tasks 1–5 complete (Recharts `3.11.3`, 6 routes verified in `/openapi.json` returning `401` unauth, `119 passed` Pytest, `typecheck` & `build` pass, demo-data notices visible). |
| **Day 13** | **Accessibility, Notifications & Tamil/English Planning** | P1 | Wire in-app `notifications` centre + unread badge; add `en`/`ta` i18n dictionary scaffold & language toggle; audit keyboard nav, ARIA labels, contrast & mobile layouts. | `VERIFIED` — Tasks 1–6 complete (`125 passed` Pytest, `typecheck` & `build` pass, backend restarted `task-1633` PID `36724`, all 6 routes `PRESENT` & `HTTP 401` unauth, WCAG AA `accent` fix `3.64:1 → 5.48:1`). |
| **Day 14** | **QA Testing, Security Audit & Bug Fixes** | P0 | Expand Pytest (RBAC, state machine, uploads, public PII leak checks) + Playwright E2E tests (citizen report → gov assign → evidence → verify → public map); fix bugs; verify no secrets committed. | `VERIFIED` — Tasks 1–5 complete (`179 passed` Pytest exit `0`, Playwright `12/12` exit `0` across `360px`/`768px`/`1280px`, `typecheck` & `build` pass, `0` secrets found, `0` orphan E2E processes). |
| **Day 15** | **Deployment Prep, Docs & Demo Rehearsal** | P0 | Prepare Vercel (`frontend`) & Render (`backend`) configs; verify production env vars & CORS; run final smoke test; polish `README.md`, architecture notes, interview talking points, and demo script. | `VERIFIED` — Tasks 1–4 complete (`180 passed` Pytest exit `0`, Playwright `12/12` exit `0`, `typecheck` & `build` pass, live dev smoke check `HEALTH: ok` / `OPENAPI_OPS: 69`, `vercel.json` & `render.yaml` ready, `README.md` + 6 `docs/*.md` verified). |

---

## Priority Cutoff Strategy (Risk Management)

If time runs tight during the 15-day schedule, **never cut security, RBAC, or core verification**. Instead, trim in this order:
1. Keep **all P0** items complete and tested (Days 1–11 core flows + Day 14–15 testing/docs).
2. Trim P2 items (already deferred: voice reporting, geographic risk scoring, external SMS/email).
3. If needed, simplify P1 extras (e.g., show starter Tamil dictionary for key navigation instead of full translation of every paragraph, keep OpenCV checks lightweight blur/brightness/histogram).

---

## Post-Prototype Expansion Roadmap (Beyond Day 15)

- Full Tamil (`ta`) localisation across every screen and taxonomy label, followed by other Indian languages.
- Voice-assisted civic reporting using browser speech recognition with accessible fallback.
- Geographic risk scoring and trend forecasting using historical multi-month datasets.
- Real notification adapters (email/SMS) after budget & DLT compliance decisions.
- Multi-district/multi-state administrative datasets to demonstrate nationwide scaling.
- Formal accessibility audit and DPDP Act 2023 privacy retention workflow review.
