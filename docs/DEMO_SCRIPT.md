# JanaSetu — Professional Project Demonstration Script (8–10 Minutes)

> **Preparation Note:** For smooth multi-role switching during an academic or placement demo, run the **local development stack** (`uvicorn` on `127.0.0.1:8000` with SQLite/demo auth enabled + Vite on `http://localhost:5173`) — simulated demo buttons are automatically disabled when `APP_ENV=production`. For live Supabase Auth proof, also keep one confirmed real citizen account ready separately.

---

| # | Section | Time | Show on Screen | Explain | Expected Outcome |
|---|---|---:|---|---|---|
| 1 | **Opening Introduction** | 0:30 | `/` Landing Page | Introduce JanaSetu (जनसेतु), Coimbatore pilot scope, and honest prototype disclaimer (simulated data, no official gov affiliation). | Live API Status badge shows `Healthy` from `GET /api/v1/health`. |
| 2 | **Real-World Problem** | 0:45 | Hero + Workflow strip | Explain wrong-department routing, unverified silent closures, missing transparency, and privacy risks in standard grievance portals. | Audience understands the 4-stage bridge workflow. |
| 3 | **JanaSetu Solution Overview** | 0:45 | Scroll to Portals section | Describe the 4-layer modular monolith, 8 canonical roles, database-backed RBAC, and zero-PII public views. | Clear mental model of Citizen, Gov Ops, Admin & Transparency portals. |
| 4 | **Language Switcher & A11y** | 0:30 | Click `தமிழ்` → `English` in header | Highlight `Noto Sans Tamil` rendering, dynamic `<html lang>`, skip-to-content link, and WCAG AA contrast (`5.48:1`). | Nav labels update instantly; visitor preference persists across reload. |
| 5 | **Citizen Portal Login** | 0:30 | `/login` → `Enter as citizen` | Explain ES256 JWKS auth for live Supabase vs. signed local HS256 demo JWT (auto-disabled in prod). | Redirects to `/citizen` showing live KPIs & My Reports. |
| 6 | **Issue Reporting & Routing** | 1:15 | `/citizen/report` | Fill title/description, pick category & Gandhipuram ward (mention `name_ta` support in Tamil), drop Leaflet pin or manual coords, pick asset type hint (`local_road`). | Submits `201 Created`, shows `JS-CBE-YYYY-NNNNNN` reference code and Option A auto-routed department. |
| 7 | **Private Evidence Upload** | 0:30 | Upload harmless sample JPEG/PNG | Explain 5 MB cap, Pillow byte-decode check, SHA-256 fingerprint, private bucket (`janasetu-evidence-private`), and short-lived 60–300 s signed URLs. | Report opens in `/citizen/issues/:id` with timeline, attachment metadata & public messaging. |
| 8 | **Government Queue & Routing** | 0:45 | Sign out → `Enter as dept_supervisor` → `/gov/queue` | Highlight fail-closed department/descendant-region scoping and `platform_admin` redaction policy. | Supervisor sees only authorized Roads issues, opens workspace. |
| 9 | **Assignment & State Machine** | 0:45 | `/gov/issues/:id` | Assign operator, show status transition (`submitted → assigned → in_progress`), note `409` on invalid jumps and `is_internal=True` staff notes hidden from citizens. | Assignment history & status timeline update atomically with audit logs. |
| 10 | **Evidence & Independent Verification** | 1:00 | Operator uploads resolution photo → Supervisor verifies | Explain SHA-256 reuse check + advisory OpenCV (`cv_advisory_v1` — **never** proof of repair) and strict `403` anti-self-verification rule. | Supervisor approves checklist; issue moves atomically to `resolved`. |
| 11 | **Notifications Centre** | 0:40 | Click bell icon → `/notifications` | Show unread count badge (`99+` cap), 8 atomic PII-free triggers, `Unread only` filter, mark-one & mark-all read (zero polling/WebSockets). | Badge drops to hidden (`0`) and shows `All caught up`. |
| 12 | **Public Transparency & Map** | 0:50 | `/transparency`, `/transparency/map`, `/transparency/issues` | Highlight **zero PII** (no title/description/address/email), rounded ~110 m coordinates, source-attributed simulated projects, and non-reporter community feedback. | Map renders rounded markers with XSS-safe DOM popups. |
| 13 | **Admin, Intelligence & Unified AI Hub** | 1:15 | `/admin`, `/gov/intelligence`, `/gov/ai` | Show redacted Audit Logs, read-only jurisdictions, Recharts observed intelligence, Module 18 advisory predictions (`insufficient_data` honesty & opt-in narrative), and `/gov/ai` Hub (`openCivicAssistant()` M15 launcher, citizen-only M16/M17 info cards, permission-gated M18). Mention AI fallback modes when no Gemini key is set. | Clear distinction between verified civic records and advisory AI outputs. |
| 14 | **Citizen AI Helpers (Optional Flashback)** | 0:30 | `/citizen/report` | Briefly mention Module 16 (Complaint Analyzer) and Module 17 (Visual Detection with `5 MB` cap & in-memory EXIF/GPS stripping) — explicit apply only, never auto-submits. | Audience sees AI assists citizens without removing human control. |
| 15 | **Security & Tech Stack Recap** | 0:30 | `docs/ARCHITECTURE.md` / terminal summary | Highlight `30` Pytest modules (`313` tests; Day 5 Task 3 ran `310/310`), `11` Playwright specs (`41/41` in Day 5 Task 3), production OpenAPI disabling, DB fail-fast guard, `vercel.json` + `render.yaml`, explicit CORS. | Reviewer sees verifiable engineering rigor. |
| 16 | **Future Scope & Conclusion** | 0:30 | Closing slide / `README.md` | Mention remaining items honestly (live `GEMINI_API_KEY` config, Redis/distributed rate limiting, `pip-audit`, `react-router-dom` v7, external email/SMS/push `FR-ACC-05`). Thank audience & invite questions. | Clean, memorable close (~10:00 total). |

---

## Honest Talking Points (What NOT to Claim Live)
- Do **not** claim official government affiliation or live municipal integration.
- Do **not** claim live Gemini responses were tested locally — without `GEMINI_API_KEY`, demonstrate honest deterministic fallbacks.
- Do **not** claim OpenCV or AI modules prove physical repair or guarantee future complaint volumes — all AI outputs are *advisory* only.
- Do **not** claim PostgreSQL `audit_logs` are blockchain-immutable — they are timestamped relational records.
- Do **not** claim Vercel/Render deployment is already live — deployment configs are prepared and verified locally; cloud provisioning is a manual next step.
