# REQUIREMENTS — JANASETU (जनसेतु)

This document defines the functional requirements (FR), non-functional requirements (NFR), user roles and permissions (RBAC matrix), security/privacy rules, external dependencies, known limitations, and unresolved decisions for the JanaSetu prototype.

### Priority Legend
- **P0 (Essential / Must Have):** Required for a credible, end-to-end 15-day demonstrable prototype.
- **P1 (Important / Should Have):** Strongly strengthens the demonstration if P0 is complete and verified.
- **P2 (Future / Planned):** Designed in the architecture now; deferred until after the 15-day core prototype.

---

## 1. Functional Requirements

### 1.1 Module A — Citizen Portal (`FR-CIT`)
| ID | Requirement | Priority | Acceptance Criteria |
| :--- | :--- | :---: | :--- |
| FR-CIT-01 | Citizens can register and log in using email and password (via Supabase Auth). | P0 | Invalid credentials fail safely; authenticated session grants `citizen` role only. |
| FR-CIT-02 | Citizens can view a personal dashboard showing their submitted issues, statuses, and notifications. | P0 | Citizen sees only their own private issue records and updates. |
| FR-CIT-03 | Citizens can submit a civic issue with title, description, category, location (map pin + optional manual address/landmark), and optional photo attachment(s). | P0 | Server validates fields, creates issue in `submitted` state, logs status history and audit record. |
| FR-CIT-04 | Citizens can upload image attachments safely (JPEG/PNG/WebP, size limit enforced server-side). | P0 | Rejected file types/oversized files return HTTP 400/413; valid files get SHA-256 hash stored. |
| FR-CIT-05 | Citizens can track an issue's lifecycle timeline, assigned department (non-personal label), and status transitions. | P0 | Every status change appears chronologically with timestamp and public-safe note. |
| FR-CIT-06 | Citizens can exchange messages/updates with assigned department staff on their own issues. | P0 | Comments persist in `issue_communications`; unauthorised users cannot read private threads. |
| FR-CIT-07 | Citizens can view resolution evidence and submit feedback (accept/confirm or rate resolution quality). | P0 | Feedback persists in `citizen_feedback`; reporter confirmation can move `pending_verification` → `closed` (subject to verification rules). |
| FR-CIT-08 | Citizens can raise a dispute if resolution is incomplete, inaccurate, or unsatisfactory. | P0 | Creates record in `disputes`, sets issue status to `disputed`, notifies supervisor. |
| FR-CIT-09 | Voice-assisted reporting (browser Web Speech API fallback to manual typing). | P2 | Documented as progressive enhancement; never blocks standard form reporting. |

### 1.2 Module B — Intelligent Issue Management (`FR-IIM`)
| ID | Requirement | Priority | Acceptance Criteria |
| :--- | :--- | :---: | :--- |
| FR-IIM-01 | System supports structured civic issue categories (8 core categories). | P0 | Categories stored in `issue_categories` table and fetched via API. |
| FR-IIM-02 | System automatically suggests or assigns a target department using `department_jurisdictions` rules based on category, region/local body, and optional asset/road class. | P0 | Routing decision is logged with matched rule explanation; falls back to district triage queue if no rule matches. |
| FR-IIM-03 | System detects potential duplicate or related issues using category + geographic proximity + text similarity + recent time window. | P0 | New submissions return candidate related issues; supervisors can mark as `duplicate` or keep separate. |
| FR-IIM-04 | System groups issues geographically for cluster/hotspot visibility. | P1 | Map/API supports grouping by ward/zone or grid cell without exposing reporter PII. |
| FR-IIM-05 | System computes an explainable priority score (`low`, `medium`, `high`, `critical`) based on category severity, duplicate count, and age/safety flags. | P0 | Priority breakdown is visible to officials; supervisors can override with mandatory reason. |
| FR-IIM-06 | Supervisors/District Admins can manually reassign an issue to a different department or jurisdiction. | P0 | Reassignment records previous/new department, reason, actor, and timestamp in `issue_assignments` and `audit_logs`. |

### 1.3 Module C — Government Operations Portal (`FR-GOV`)
| ID | Requirement | Priority | Acceptance Criteria |
| :--- | :--- | :---: | :--- |
| FR-GOV-01 | Department staff (`dept_operator`, `dept_supervisor`) have a dedicated operations dashboard scoped to their department. | P0 | Cannot access private queues of unrelated departments unless holding higher admin role. |
| FR-GOV-02 | Supervisors can review incoming reports, filter by status/priority/category/date, and assign issues to operators. | P0 | Assignment updates `issue_assignments` and creates notification for the operator. |
| FR-GOV-03 | Supervisors can monitor operator workload (open assigned issues count by status and priority). | P1 | Workload table/chart updates live from database queries. |
| FR-GOV-04 | Operators can post progress updates and advance valid statuses (`assigned` → `in_progress` → `pending_verification`). | P0 | Backend enforces state-transition rules; invalid jumps are rejected with HTTP 409/422. |
| FR-GOV-05 | Operators can submit resolution evidence (after-repair photo(s), notes, optional capture timestamp/coordinates). | P0 | Stored in `resolution_evidence` with SHA-256 fingerprint and metadata. |
| FR-GOV-06 | Officials can communicate with citizens via public-safe status notes or direct issue thread messages. | P0 | Internal-only staff notes are strictly flagged (`is_internal = true`) and hidden from citizens and public. |

### 1.4 Module D — Verification & Accountability (`FR-VER`)
| ID | Requirement | Priority | Acceptance Criteria |
| :--- | :--- | :---: | :--- |
| FR-VER-01 | Store before (issue attachment) and after (resolution evidence) images side by side for human inspection. | P0 | Both images accessible via authorised signed URLs in review screen. |
| FR-VER-02 | Capture evidence metadata (file size, MIME type, upload timestamp, uploader ID, optional EXIF date/GPS if present, explicit flag when EXIF is missing). | P0 | Missing EXIF is surfaced honestly, never silently fabricated. |
| FR-VER-03 | Compute and store SHA-256 file integrity fingerprint on upload for both issue attachments and resolution evidence. | P0 | Exact duplicate file reuse across before/after or unrelated issues triggers a review warning. |
| FR-VER-04 | Run basic OpenCV checks on before/after images (image validity, dimensions, blur/brightness warning, simple perceptual/structural similarity flag). | P1 | Produces informational **review signals** only — never auto-approves or auto-claims repair completion. |
| FR-VER-05 | Require human verification record (`verification_records`) by a supervisor/admin before moving to `resolved`. | P0 | Operator who uploaded evidence cannot self-verify their own work (separation of duties). |
| FR-VER-06 | Support citizen reporter feedback and optional independent community feedback on publicly visible resolved issues. | P1 | Stored in `citizen_feedback` with `feedback_type` (`reporter` or `community`). |
| FR-VER-07 | Support dispute submission and supervisor reopening workflow (`disputed` → `reopened` → `assigned`/`in_progress`). | P0 | Full history preserved; prior evidence is never deleted or overwritten. |
| FR-VER-08 | Maintain append-only timestamped audit logs (`audit_logs`) for critical actions (role changes, assignments, status updates, verifications, disputes, deletions/flags). | P0 | Clearly described as database audit logging (NOT blockchain or tamper-proof hardware). |

### 1.5 Module E — Civic Intelligence (`FR-INT`)
| ID | Requirement | Priority | Acceptance Criteria |
| :--- | :--- | :---: | :--- |
| FR-INT-01 | Maintain infrastructure asset records (`infrastructure_assets`) for roads, drains, streetlamp zones, and public facilities. | P1 | Seeded with simulated Coimbatore assets; issues can optionally link to an asset. |
| FR-INT-02 | Detect recurring issues (multiple issues at the same asset or within small radius/time window). | P1 | Flags recurring assets/areas on analytics dashboard. |
| FR-INT-03 | Generate civic hotspot summaries (area/ward concentration by category and status). | P1 | Rendered as map markers/clusters and Recharts bar/summary charts. |
| FR-INT-04 | Produce transparent, rule-based preventive maintenance recommendations (e.g., "3+ drainage reports in Ward X within 60 days"). | P1 | Explains the exact threshold/count triggering the recommendation. |
| FR-INT-05 | Department performance analytics (counts, average resolution time, reopen/dispute rate). | P1 | Clearly labelled as based on demonstration data during pilot. |
| FR-INT-06 | Geographic risk analysis scoring (historical density + open critical count). | P2 | Architecture ready; advanced statistical modeling deferred post-pilot. |

### 1.6 Module F — Public Transparency (`FR-PUB`)
| ID | Requirement | Priority | Acceptance Criteria |
| :--- | :--- | :---: | :--- |
| FR-PUB-01 | Provide public issue statistics (total, open, in progress, pending verification, resolved, closed) with demo data banner. | P0 | Accessible without login; calculated from database aggregations. |
| FR-PUB-02 | Provide an aggregated public issue map (Leaflet + OpenStreetMap) showing privacy-safe coordinates (rounded/grid-snapped for sensitive reports). | P0 | Never returns reporter email, phone, full name, or exact home address. |
| FR-PUB-03 | Display publicly permitted resolution summaries (category, ward, department, status dates, anonymised verification outcome). | P0 | Respects `is_public = true` visibility flags. |
| FR-PUB-04 | Display department activity summaries (volume handled, average resolution duration). | P1 | Generated via aggregated backend queries. |
| FR-PUB-05 | Display civic/public project records (`public_projects`) with explicit source attribution and simulated-data badge. | P1 | Every project record includes `source_name`, `source_type` (`simulated` / `official_public`), and `last_updated_at`. |

### 1.7 Module G — Accessibility & Communication (`FR-ACC`)
| ID | Requirement | Priority | Acceptance Criteria |
| :--- | :--- | :---: | :--- |
| FR-ACC-01 | Mobile-responsive layout across phone (360px+), tablet (768px+), and desktop (1280px+). | P0 | Core flows usable without horizontal overflow on mobile. |
| FR-ACC-02 | Accessible navigation: semantic HTML, keyboard focus outlines, ARIA labels on icon buttons, WCAG AA contrast targets. | P0 | Verified during QA pass. |
| FR-ACC-03 | In-app notification centre (`notifications`) for status changes, assignments, comments, verification requests, and disputes. | P1 | Unread count badge and mark-as-read action persisted in DB. |
| FR-ACC-04 | Tamil (`ta`) and English (`en`) interface planning (i18n structure, language switcher scaffold, Tamil font stack). | P1 | Key headings/labels prepared in translation dictionaries; full Tamil translation of all copy may complete progressively. |
| FR-ACC-05 | External email/SMS/push notifications. | P2 | Deferred post-pilot; interface adapter pattern noted in architecture. |

---

## 2. Non-Functional Requirements (`NFR`)

| ID | Category | Requirement |
| :--- | :--- | :--- |
| NFR-01 | **Security** | All protected endpoints enforce JWT authentication and backend RBAC. No frontend-only security checks. |
| NFR-02 | **Privacy** | Public APIs never expose PII (`email`, `phone`, `auth_id`, private attachments, internal staff notes). |
| NFR-03 | **Validation** | All API inputs validated using Pydantic v2 schemas; SQL handled exclusively via parameterized queries/ORM. |
| NFR-04 | **File Safety** | Upload allowlist (MIME + extension check), max file size (default 5 MB/image), randomized server filenames, SHA-256 hash stored, private bucket with signed URLs for restricted images. |
| NFR-05 | **Rate Limiting** | Apply basic rate limiting on auth/public/submission endpoints to reduce abuse (in-app lightweight limiter or proxy-level on Render). |
| NFR-06 | **Reliability** | Standardised JSON error responses without leaking stack traces or secrets in production mode. |
| NFR-07 | **Performance** | Paginated list endpoints (`limit`/`offset` or cursor); database indexes on foreign keys, status, category, timestamps, and coordinates. Target `< 500ms` typical API latency on pilot dataset (excluding cold start on free-tier hosting). |
| NFR-08 | **Maintainability** | Modular monolith separation (`api` → `services` → `repositories` → `models`), typed TypeScript frontend, clear docstrings and README setup steps. |
| NFR-09 | **Testability** | Automated backend API/unit tests (`pytest`) and core frontend end-to-end tests (`playwright`). |
| NFR-10 | **Accessibility** | Target WCAG 2.1 AA contrast ratios, readable font sizes, keyboard navigability, responsive layouts. |
| NFR-11 | **Honesty & Attribution** | Clear demonstration-data notices on all dashboards, maps, analytics, and simulated government accounts. |

---

## 3. User Roles & RBAC Permission Matrix

All government roles below are **simulated prototype roles**. Permissions are enforced in the FastAPI backend (and reinforced with Supabase Row Level Security where applicable).

**Legend:** `✔` Allowed | `Scoped` Allowed only within own issues / own department / own region | `✖` Denied

| Capability / Action | Public Visitor | Citizen | Dept Operator | Dept Supervisor | District Admin | State Admin | Central Admin | Platform Admin |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| View public stats, map & projects (anonymised) | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| Create civic issue report | ✖ | ✔ | ✔* | ✔* | ✖ | ✖ | ✖ | ✖ |
| View own submitted issues (private details) | ✖ | Scoped | Scoped | Scoped | ✖ | ✖ | ✖ | ✖ |
| View department issue queue | ✖ | ✖ | Scoped (assigned) | Scoped (dept) | Scoped (district) | Scoped (state) | Scoped (central) | ✔ (audit) |
| Assign / reassign issues | ✖ | ✖ | ✖ | Scoped (dept) | Scoped (district) | Scoped (state) | Scoped (central) | ✔ |
| Change operational status (`in_progress`, etc.) | ✖ | ✖ | Scoped (assigned) | Scoped (dept) | Scoped (override) | Scoped (override) | Scoped (override) | ✖ |
| Submit resolution evidence | ✖ | ✖ | Scoped (assigned) | Scoped (dept) | ✖ | ✖ | ✖ | ✖ |
| Verify resolution (`pending_verification` → `resolved`) | ✖ | ✖ | ✖ | Scoped (not own upload) | Scoped (district) | Scoped (state) | Scoped (central) | ✖ |
| Submit reporter feedback / dispute | ✖ | Scoped (own issue) | ✖ | ✖ | ✖ | ✖ | ✖ | ✖ |
| Submit community feedback (public resolved issue) | ✖ | ✔ | ✖ | ✖ | ✖ | ✖ | ✖ | ✖ |
| Reopen disputed issue | ✖ | ✖ | ✖ | Scoped (dept) | Scoped (district) | Scoped (state) | Scoped (central) | ✖ |
| View internal staff notes | ✖ | ✖ | Scoped (dept) | Scoped (dept) | Scoped (district) | Scoped (state) | Scoped (central) | ✔ |
| Manage departments / jurisdictions / categories | ✖ | ✖ | ✖ | ✖ | Scoped (view/suggest) | Scoped (view/suggest) | Scoped (view/suggest) | ✔ |
| View administrative analytics | ✖ | ✖ | ✖ | Scoped (dept) | Scoped (district) | Scoped (state) | Scoped (central) | ✔ |
| View platform audit logs | ✖ | ✖ | ✖ | Scoped (dept actions) | Scoped (district) | Scoped (state) | Scoped (central) | ✔ |

*\*An operator or supervisor may report an issue in their personal capacity as a resident only if also assigned the `citizen` role, or using a separate citizen demo account. Self-verification of own uploaded evidence is always blocked.*

---

## 4. Security & Privacy Requirements Summary

1. **Secrets Management:** API keys, database URLs, and JWT secrets exist only in environment variables (`.env`, Render/Vercel secret stores). `.env` is strictly gitignored. `.env.example` contains placeholders only.
2. **Backend-First Authorization:** Even if a user modifies the browser UI or calls API routes directly with `curl`, FastAPI validates the Supabase JWT signature, loads the user's roles/scopes from the database, and enforces RBAC.
3. **Least Privilege Data Exposure:** Separate Pydantic response schemas for `PublicIssueResponse`, `CitizenIssueResponse`, and `OfficialIssueResponse` prevent accidental leakage of PII or internal notes.
4. **File Upload Hardening:** Validate actual image content (magic bytes / Pillow or OpenCV decode check), not just file extension; strip risky metadata before public display if needed; keep original restricted inside controlled storage.
5. **Privacy on Maps:** Exact coordinates of citizen-submitted issues at private residences are rounded/anonymised (e.g., ~100m grid precision or ward centroid option) on public endpoints.
6. **Honest Security Positioning:** No claims of military-grade security, zero-vulnerability guarantees, or blockchain immutability.

---

## 5. External Dependencies & Third-Party Services

| Service / Library | Purpose | Account Needed? | Free-Tier / Prototype Caveat |
| :--- | :--- | :---: | :--- |
| **Supabase** | PostgreSQL database, Auth, Storage | Yes (Day 3+) | Free projects may pause after inactivity; PostGIS extension must be verified before use. |
| **OpenStreetMap + Leaflet** | Interactive civic maps | No API key | Respect OSM tile usage policy (no heavy bulk scraping; add required attribution). |
| **Vercel** | Frontend hosting (React/Vite) | Yes (Day 15) | Free hobby tier suitable for prototype demo. |
| **Render** | Backend hosting (FastAPI) | Yes (Day 15) | Free tier sleeps when idle (cold start latency on first request). |
| **GitHub** | Version control & repo hosting | Yes (Optional Day 2+) | Never commit `.env` or real secrets. |
| **Python / OpenCV** | Local image processing & integrity signals | No | Heavier wheel size; use `opencv-python-headless` on servers without GUI libs. |

---

## 6. Known Limitations (Prototype Phase)

1. **Simulated governance:** All authorities, queues, and SLAs are simulated for demonstration.
2. **No official emergency channel:** Emergency issues cannot be dispatched through JanaSetu.
3. **Photo evidence limits:** Automated OpenCV checks detect quality/similarity anomalies only; they cannot confirm physical repair without human/citizen verification.
4. **Hosting cold starts:** Free-tier backend services may take 30–60 seconds to wake on first request during live demos.
5. **Single-city seed data:** Deep sample data focuses on Coimbatore; nationwide hierarchy exists structurally but is not pre-populated with all Indian districts.
6. **Partial automation for notifications:** Real SMS/WhatsApp delivery requires paid telecom providers and DLT registration in India; prototype uses in-app notifications.

---

## 7. Unresolved Decisions (To Confirm Before Relevant Day)

| ID | Question | Target Decision Point | Default Assumption |
| :--- | :--- | :--- | :--- |
| UQ-01 | Is PostGIS enabled and usable smoothly in our Supabase project plan? | Day 3 | Test in Supabase SQL Editor; fall back to indexed `latitude`/`longitude` + Haversine SQL/Python helper if needed. |
| UQ-02 | Should Supabase Auth be verified via JWKS/JWT secret in FastAPI, and should service-role key stay exclusively on backend? | Day 3–4 | Yes: frontend uses anon key + Auth; FastAPI verifies JWT and uses controlled DB access. |
| UQ-03 | How strictly should public map coordinates be rounded for privacy? | Day 11 | Round to 3 decimal places (~110m) on public map endpoints, or show ward cluster markers by default. |
| UQ-04 | Should full Tamil translation cover all screens by Day 15 or start with landing + citizen reporting + navigation? | Day 13 | Start with i18n architecture + core citizen-facing labels, clearly noting ongoing Tamil expansion. |
| UQ-05 | Will demo video/screenshots use purely synthetic images or open-licensed civic photos? | Day 9 | Use clearly labelled synthetic/placeholder or open-licensed sample photos with proper attribution. |
| UQ-06 | Which local geocoding option (if any) will convert map pins to readable addresses without paid API keys? | Day 5 | Manual address/landmark entry + optional rate-limited Nominatim lookup with manual fallback (never required). |
