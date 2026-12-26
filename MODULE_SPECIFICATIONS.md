# MODULE SPECIFICATIONS — JANASETU (जनसेतु)

This document defines the user journeys, screens, business logic, API contracts, state transitions, and prototype boundaries for **Modules A through G**.

---

## Canonical Issue Lifecycle State Machine

Every civic issue must follow valid transitions enforced on the backend (`issue_state_service.py`). Invalid jumps are rejected with HTTP `409 Conflict`.

```text
submitted ──► under_review ──► assigned ──► in_progress ──► pending_verification
    │              │              │               │                  │
    │              ├──► duplicate ├──► rejected   │                  ├──► resolved ──► closed
    │              └──► rejected  └──► (reassign) │                  │       │
    └─────────────────────────────────────────────┘                  │       ▼
                                                                     └──► disputed ──► reopened ──► assigned / in_progress
```

| From Status | Allowed To Status | Authorised Roles | Mandatory Requirement |
| :--- | :--- | :--- | :--- |
| `(new)` | `submitted` | `citizen` (or resident) | Validated category, title, description, coordinates |
| `submitted` | `under_review`, `assigned`, `duplicate`, `rejected` | `dept_supervisor`, `district_admin`, `state_admin`, `central_admin`, auto-router | Routing note or reason if duplicate/rejected |
| `under_review` | `assigned`, `duplicate`, `rejected` | `dept_supervisor`, scoped admins | Target department/operator or rejection reason |
| `assigned` | `in_progress`, `assigned` (reassign), `under_review` | `dept_operator` (assigned), `dept_supervisor`, scoped admins | Assignment note |
| `in_progress` | `pending_verification`, `assigned` (reassign) | `dept_operator` (assigned), `dept_supervisor` | At least 1 `resolution_evidence` record required for `pending_verification` |
| `pending_verification` | `resolved`, `in_progress` (needs rework), `disputed` | `dept_supervisor` / admins (not own upload); reporter can dispute | `verification_records` entry required for `resolved` |
| `resolved` | `closed`, `disputed` | Reporter (`closed` or `disputed`), `dept_supervisor` / admins (`closed` after review window) | Feedback or dispute reason |
| `disputed` | `reopened`, `closed` (dismissed with note) | `dept_supervisor`, scoped admins | Mandatory review note explaining decision |
| `reopened` | `assigned`, `in_progress` | `dept_supervisor`, scoped admins | New assignment or action plan note |

---

## Module A — Citizen Portal (`Priority: P0`)

### Purpose
Provide residents a simple, accessible place to report civic issues, track real progress, communicate with assigned departments, inspect resolution proof, and dispute unsatisfactory closures.

### Key Pages
1. `/login` & `/register` — Auth screens with clear demo-account note.
2. `/citizen` — Citizen Dashboard (my open issues, pending citizen review, resolved count, recent notifications).
3. `/citizen/report` — Step-by-step Issue Reporting form (details → category & road/asset hint → Leaflet map pin + landmark → optional photo upload → duplicate check preview → submit).
4. `/citizen/issues/:id` — Issue Detail & Timeline (status history, department label, before/after comparison when uploaded, message thread, accept/rate feedback, raise dispute).

### Core Rules
- Residents cannot select internal department assignments directly, though they may choose an optional `asset_class_hint` (e.g., *Local Street*, *State Highway*, *National Highway*, *Not sure*) to help routing.
- Private contact details (`email`, `phone`) are visible only to the citizen themselves and strictly masked from public views.
- Upload validates JPEG/PNG/WebP ≤ 5 MB and computes SHA-256 on the backend.

---

## Module B — Intelligent Issue Management (`Priority: P0 Core / P1 Clustering`)

### Purpose
Organise incoming reports consistently using transparent, explainable rules rather than manual guesswork.

### Components
1. **Categorisation:** 8 core categories stored in `issue_categories` (`roads_potholes`, `drainage_sewage`, `water_supply`, `streetlights`, `waste_management`, `public_facilities`, `blocked_roads`, `civic_disruptions`).
2. **Jurisdiction Routing Engine (`routing_service.py`):**
   - Matches `(category_id, region_id, local_body_id, asset_class_hint)` against `department_jurisdictions` ordered by `match_priority DESC`.
   - Falls back to parent region rule (e.g., Ward → Zone → District) if no exact ward rule exists.
   - Always logs `routing_rule_id` and human-readable `routing_explanation`.
   - *Manual reassignment* always overrides auto-routing while logging old/new department and reason.
3. **Duplicate & Related Issue Detector (`duplicate_service.py`):**
   - Searches issues in the same category submitted within the last 30 days within `150 m` (configurable).
   - Computes simple token/TF-IDF text similarity on `title + description`.
   - Returns candidate matches (`relation_type = duplicate_of | related_to`) for citizen preview and supervisor review.
   - Never auto-deletes a report.
4. **Priority Assessment (`priority_service.py`):**
   - Transparent score (`0–100`) = `(base_severity × 15)` + `(safety_hazard_flag ? 25 : 0)` + `min(linked_duplicates × 5, 15)` + `min(age_days × 0.5, 10)`.
   - Bands: `< 35` = `low`, `35–59` = `medium`, `60–79` = `high`, `80+` = `critical`.
   - Breakdown saved as JSON (`priority_breakdown`). Supervisors can override with mandatory reason.

---

## Module C — Government Operations Portal (`Priority: P0 Core / P1 Workload`)

### Purpose
Enable simulated department operators and supervisors to triage, assign, track, execute, and update civic work cleanly.

### Key Pages
1. `/gov` — Department Operations Dashboard (queue KPIs, SLA watch, pending verification count, operator workload chart).
2. `/gov/queue` — Filterable Issue Queue (status, priority, category, ward, assigned operator, recurring flag).
3. `/gov/issues/:id` — Official Workspace (routing & duplicate review panel, assign/reassign controls, internal notes vs. public replies, status transition bar, resolution evidence upload).
4. `/admin` — District / State / Central / Platform Admin Console (cross-department oversight, jurisdiction rules manager, simulated demo accounts overview, audit logs).

### Core Rules
- Department staff see issues scoped strictly to their department (`user_roles.department_id`) unless granted a higher district/state/central/platform scope.
- Internal notes (`is_internal = true`) are styled visually distinct and stripped at the API layer for non-staff roles.
- Every reassignment requires a reason recorded in `issue_assignments`.

---

## Module D — Verification & Accountability (`Priority: P0 Core / P1 OpenCV & Community`)

### Purpose
Replace "marked fixed with no proof" with structured, multi-signal verification and honest auditability.

### Key Features
1. **Before & After Viewer:** Side-by-side layout displaying citizen attachment(s) alongside operator resolution evidence.
2. **Evidence Metadata & Integrity Fingerprint:** Displays upload timestamp, file size, MIME type, image dimensions, SHA-256 fingerprint (shortened display with copy full hash), and EXIF presence indicator (*"EXIF not available"* shown plainly when stripped/missing).
3. **Hash Reuse Detection:** Checks if the uploaded after-photo SHA-256 matches the before-photo or any prior evidence photo in the DB and flags a warning badge.
4. **OpenCV Advisory Signals (P1):**
   - Sharpness/blur check (Laplacian variance threshold).
   - Exposure/brightness check (mean luminance).
   - Simple resized structural/histogram similarity signal comparing before & after (high similarity warns *"Images appear very similar — please inspect closely"*).
   - Clearly labelled: **"Automated advisory check only — human verification required."**
5. **Human Verification Gate:** Supervisor submits `verification_records` (`approved`, `needs_rework`, `rejected`) with checklist items and mandatory remarks. Backend blocks self-verification (`verifier_id == evidence.submitted_by`).
6. **Citizen & Community Feedback:** Reporter confirms satisfaction or disputes (`citizen_feedback` with `feedback_type = 'reporter'`); other logged-in citizens may submit independent community feedback (`feedback_type = 'community'`) on public resolved issues (P1).
7. **Dispute & Reopening:** Dispute creates a `disputes` record, transitions issue to `disputed`, notifies supervisor, and allows reopening without deleting prior evidence.
8. **Timestamped Audit History:** Append-only `audit_logs` view scoped by role. Never described as blockchain or immutable hardware.

---

## Module E — Civic Intelligence (`Priority: P1 Core / P2 Risk Model`)

### Purpose
Transform raw civic reports into practical insights for preventive maintenance and better resource planning.

### Key Features (Page: `/gov/intelligence` or `/admin/intelligence`)
1. **Infrastructure Asset Registry:** Simulated Coimbatore assets (`infrastructure_assets`) optionally linked to issues.
2. **Recurring Issue Detection:** Queries assets/grid cells with `≥ 2` distinct issues in the same category within 60 days.
3. **Civic Hotspot Analysis:** Ward/zone aggregation + Leaflet marker/circle intensity overlay showing concentrated problem areas.
4. **Preventive Maintenance Recommendations:** Transparent rule-based cards (e.g., *"Ward W04 (Simulated) recorded 4 drainage reports in 45 days → Recommend scheduled desilting inspection."*).
5. **Department Performance Analytics:** Recharts visualisations for resolution count, average hours to resolve, backlog age, dispute rate, and reopen rate — clearly labelled *"Based on simulated demonstration data."*
6. **Geographic Risk Analysis (P2):** Deferred beyond the 15-day core prototype; architecture ready.

---

## Module F — Public Transparency (`Priority: P0 Core / P1 Projects`)

### Purpose
Allow any visitor — without signing in — to inspect how JanaSetu tracks civic issues and department activity while protecting individual citizen privacy.

### Key Pages
1. `/` — JanaSetu Landing Page (identity, mission, how it works, Coimbatore pilot banner, live public snapshot once connected).
2. `/transparency` — Public Transparency Dashboard (KPI cards, category/status Recharts graphs, department activity table, demo data disclaimer).
3. `/transparency/map` — Aggregated Public Issue Map (Leaflet + OpenStreetMap showing rounded coordinates `public_lat/public_lng`, category filters, click summary popup with NO PII).
4. `/transparency/projects` — Public Projects Directory (`public_projects` showing source attribution and `simulated` badge).

### Privacy Guarantee
- Zero citizen names, emails, phones, exact house addresses, private photos, or internal staff notes are returned by `/api/v1/public/*`.

---

## Module G — Accessibility & Communication (`Priority: P0 Responsive / P1 i18n & In-App Alerts / P2 Voice`)

### Components
1. **Responsive Design:** Mobile-first breakpoints tested at 360px, 768px, and 1280px+.
2. **Accessible UI Standards:** Semantic headings, keyboard focus rings, ARIA labels, accessible tables/modals, WCAG AA contrast, icon+text status badges.
3. **In-App Notifications (`notifications`):** Triggered by issue creation, assignment, status change, official message, evidence upload, verification decision, and dispute.
4. **Tamil & English Planning (`i18n`):** Language context (`en` / `ta`) with structured JSON dictionaries and Tamil font fallback (`Noto Sans Tamil`). Prototype ships English complete + core Tamil navigation/labels scaffold.
5. **Voice-Assisted Reporting (P2):** Optional Web Speech API microphone button inside report description box (future progressive enhancement).
6. **External Channels (P2):** Notification service designed with an adapter seam for future email/SMS gateways.
