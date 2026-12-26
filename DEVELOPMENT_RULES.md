# DEVELOPMENT RULES — JANASETU (जनसेतु)

These rules govern **every day and every conversation** of JanaSetu development. Both human developer and AI development partner must follow them consistently.

---

## 1. Workflow & Context Continuity Rules

1. **Read before modifying:** Before starting any new day or conversation, inspect the project files and read `PROJECT_PROGRESS.md`, `DECISION_LOG.md`, and the relevant specification docs (`SYSTEM_ARCHITECTURE.md`, `DATABASE_DESIGN.md`, `REQUIREMENTS.md`).
2. **One phase at a time:** Do not jump ahead to future days without explicit confirmation.
3. **Never rewrite silently:** Do not change established architecture, stack, folder structure, roles, or database names without explaining the reason and recording it in `DECISION_LOG.md`.
4. **Update progress after every phase:** Record files created/modified, dependencies added, commands run, real test results, errors encountered, and remaining tasks in `PROJECT_PROGRESS.md`.
5. **Beginner-friendly mentoring:** Explain *why* each technical piece exists in plain language, and provide exact copy-paste instructions whenever manual dashboard setup (e.g., Supabase, Render, Vercel) is required.

---

## 2. File Safety & Integrity Rules

6. **Inspect first:** Check existing files before editing or generating.
7. **Never delete files** without explicit user approval.
8. **Never overwrite working code unnecessarily:** Make focused, incremental edits.
9. **Keep documentation accurate:** If implementation diverges from a doc, update the doc right away so docs never lie about the code.

---

## 3. Coding Standards

### Frontend (React + TypeScript + Vite + Tailwind)
- Use strict TypeScript types; avoid `any` unless briefly justified.
- Keep components small, focused, and reusable inside `components/` or feature folders.
- Do not put raw API `fetch` URLs everywhere; route requests through `src/services/`.
- Build responsive mobile-first layouts (`360px+`, `768px+`, `1280px+`).
- Never rely on colour alone for status (pair colour + icon + text label).
- Label every simulated dataset, account, map, and metric clearly as **Demonstration Data**.

### Backend (Python + FastAPI)
- Follow the 4-layer modular monolith flow: `api/v1` (HTTP + auth + Pydantic) → `services` (business rules) → `repositories` (SQL/ORM) → `models` (tables).
- Validate all inputs with Pydantic schemas and use separate output schemas (`Public*`, `Citizen*`, `Official*`).
- Use clear type hints and short docstrings explaining purpose and key constraints.
- Use HTTP status codes accurately (`200`, `201`, `400`, `401`, `403`, `404`, `409`, `413`, `422`, `500`).
- Handle errors via centralised exception handlers returning safe, structured JSON (no stack traces sent to clients).

### Database (PostgreSQL / Supabase)
- Use `snake_case` plural table names matching `DATABASE_DESIGN.md`.
- Always use foreign keys, `NOT NULL`, `UNIQUE`, and `CHECK` constraints where data integrity matters.
- Use parameterized queries/ORM only — never interpolate user input into raw SQL strings.
- Store coordinates in `issue_locations` and expose only rounded `public_lat`/`public_lng` on public endpoints.

---

## 4. Security, Privacy & Honesty Rules

10. **Never commit secrets:** `.env`, service-role keys, database passwords, JWT secrets, or tokens must never enter Git. Maintain `.env.example` with placeholders only.
11. **Backend-enforced RBAC:** Never rely on hiding frontend buttons for security. Verify JWT + DB roles/scopes in FastAPI on every protected endpoint.
12. **No PII in public APIs:** Public transparency routes must never return `email`, `phone`, reporter names, exact addresses, private attachments, or internal staff notes.
13. **Validate uploads safely:** Check file extension, MIME type, image decode validity, max file size, store under random UUID filenames in private buckets, and record SHA-256 hash.
14. **Never fake official government status:** Do not use real government emblems, seals, logos, or claims of official government approval/integration.
15. **Never overclaim AI or security:**
    - Automated OpenCV/hash checks are **advisory verification signals**, never proof of completed physical repair.
    - Relational audit logs are **timestamped database records**, never blockchain or tamper-proof hardware.
16. **Never fabricate statistics or test results:** Only report tests that were actually executed and quote their real outcome. Label all prototype sample data clearly as simulated/demonstration data.

---

## 5. Testing & Debugging Rules

17. **Find root causes:** When an error happens, diagnose the actual cause, explain it clearly, and fix it properly (no hacky suppressions).
18. **Test every critical workflow:**
    - Auth & RBAC (`401` unauthenticated, `403` wrong role/dept)
    - Issue lifecycle transitions (`409` invalid jumps)
    - Separation of duties (cannot self-verify own evidence)
    - Upload validation (reject invalid MIME/oversized files)
    - Public API privacy (no PII or internal notes)
19. **Honest verification reports:** Distinguish clearly between *"implemented"* and *"executed and verified"*.

---

## 6. Git & Commit Discipline (When Git Is Initialised on Day 2+)

- Use clear, descriptive commit messages (e.g., `docs: complete day 1 foundation blueprint`, `feat(api): add issue routing service`).
- Before every push, check `git status` and confirm no `.env`, `node_modules/`, `__pycache__/`, `.venv/`, or secret files are staged.
