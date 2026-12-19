# CareLink progress

## Doctor–patient messaging — implementation checkpoint (December 18, 2026)

Added appointment-authorized direct messaging for verified doctors and their
linked patients. PostgreSQL-backed conversations and messages support paginated
history, unread counts, read receipts, client-message idempotency, retry-safe
sends and persisted timestamps. A bounded Server-Sent Events endpoint provides
Vercel-compatible message/typing updates; clients reconnect and fall back to
status polling when a stream closes. Every conversation and message operation
re-checks the qualifying appointment link, and admin/unassigned access is denied.

Added responsive Astro `/patient/messages` and `/doctor/messages` workspaces with
conversation lists, connection/typing indicators, compact message bubbles,
appointment-contact selectors, loading/empty/error states and retry controls.
Workspace navigation links are
available for both roles. Migration `p9f0a1b2c345` adds the direct messaging
tables, indexes and idempotency constraint; it is applied to the configured
development database, whose current head is `p9f0a1b2c345`.

Verification: focused messaging authorization/idempotency tests **3 passed**,
Ruff passed, Alembic drift check passed, Astro check, ESLint, frontend tests
(**34 passed**) and production build passed. Neon DNS/TCP was restored under
network-approved execution. The full backend suite reached 99% with no reported
failures before its long-running terminal session closed; a definitive aggregate
was not recorded, so this is not claimed as a full-suite pass. Authenticated
browser messaging acceptance remains pending synthetic account access.
No new environment variables are required; messaging uses the existing JWT
cookie/API configuration. SSE is bounded to five two-second heartbeats per
request for serverless limits, then reconnects or falls back to status polling.
The existing `medical_models` registry was also registered in SQLAlchemy metadata
so the live Alembic drift check remains clean; no schema change was introduced.

Last updated: 2026-12-10 (Asia/Karachi).

## Specialty discovery — implementation checkpoint (December 18, 2026)

Added a centralized 16-category specialty catalog with deterministic aliases,
verified-doctor counts and the public `GET /api/v1/specialties` endpoint. Doctor
directory search now supports category slugs, alias-aware filtering, city/name/
specialization search, sorting and URL-compatible pagination while retaining the
existing verified-only visibility rules. Patient discovery now opens with
specialty cards and shareable `?specialty=` results, with loading/error/empty
states and responsive doctor cards. Doctor registration accepts standardized
specialties plus a validated Other description; admin verification can filter by
specialty. Existing profile, booking and authentication flows were preserved.

Verification: specialty unit tests 2 passed; Ruff, Astro check, ESLint, frontend
tests (34) and production build passed. Database-backed discovery/registration
tests were attempted but blocked by local Neon test-host DNS resolution; rerun
them when `carelink_test` connectivity is available. No migration was required.

## Current status — Day 05/06 records implemented; durable storage gate open

Structured history, private document APIs and the patient records frontend are
implemented. The Day 06 durable-storage acceptance gate remains open. Migrations are
applied test-first; `carelink_test` and `carelink_dev`
both report head `h1d2e3f4a567` with clean drift checks. Backend history tests: 14
passed; patient-record API tests: 7 passed. Frontend: 31 tests passed, with check,
lint and production build passing. Credential rotation remains an acknowledged
security blocker; local synthetic-data work is authorized to continue. No deployment
is claimed: local private file storage is ephemeral and needs a free durable provider.

## Day 04 baseline — Phases 4.1-4.7

Appointment models, availability/slot APIs, booking, double-booking protection,
lifecycle transitions/audit history and appointment frontend workflows are recorded
complete. Migration head `e7a8b9c0d123` is reported applied to `carelink_test` and
`carelink_dev`; Alembic drift checks were reported clean.

User-reported manual results: 41 authentication tests and 34 appointment integration
tests passed; the full backend regression also passed, but the available report does
not provide its aggregate total. Frontend results: 26 tests passed. Do not infer a
total by adding these groups because overlap/collection scope is not documented.

Day 04 details: [DAY_04_REPORT.md](DAY_04_REPORT.md). Outstanding gates include
authenticated browser/network acceptance, reliable live Neon DNS/connectivity,
production third-party-cookie behavior, confirmation of credential rotation, Astro
security advisories, zero-cost hosting eligibility/limits, durable private storage,
and remaining clinical privacy/release requirements. No deployment is claimed.

## Day 05 — Phase 5.1 patient history persistence (December 10, 2026)

Implemented a structured patient-history model for conditions, allergies,
medications, surgeries, family history, lifestyle and vaccinations, plus
appointment-linked consultation history. Allergy severity/reaction and current or
previous medication dosage/frequency are database-validated. Records include
author, provenance, UTC audit timestamps, soft-archive metadata and before/after
audit events. Consultation rows are constrained to the same patient and doctor as
their appointment. JSONB details are retained for future retrieval indexing;
PostgreSQL remains authoritative. API and UI details are listed in the Day 05/06
follow-up section below.

Migration `f8b9c0d1e234` follows `e7a8b9c0d123`. Initial integration testing exposed
two PostgreSQL CHECK constraints that accepted missing reaction/frequency values
because SQL NULL evaluates to unknown. Corrective migration `g9c0d1e2f345` adds
explicit non-NULL checks. Both migrations were applied to `carelink_test`; all 14
history integration tests then passed (one existing Starlette/httpx deprecation
warning). Only after that pass, both migrations were applied to `carelink_dev`.
Both databases verify TLS, Alembic head `h1d2e3f4a567`, and `alembic check` reports
no new operations (clean schema drift).

Additional checks: **8 `test_database.py` tests passed**; Ruff lint and format passed;
ORM mapper configuration, PostgreSQL DDL compilation, offline migration compilation
and `git diff --check` passed. A diagnostic redaction regression was added after an
earlier failed test emitted a credential-bearing driver mapping. Credential rotation
remains unconfirmed and is explicitly deferred for local synthetic-data development;
keep it as a security/release blocker. No credential value is recorded here.

### Day 05/06 follow-up — Patient records workflow (December 10, 2026)

Added `PatientDocument` metadata and private local storage for validated PDF/JPEG/PNG
files. Uploads have bounded size, generated opaque keys, SHA-256 checksums and PDF
text extraction with page/text limits; document responses omit storage keys and
extracted text. Added patient-owned history CRUD/archive, verified linked-doctor
reads, document listing/download/archive and patient/linked-doctor timeline routes.
The Astro `/patient/records` page uses the authenticated client for real API
responses, conditional allergy/medication fields, upload/download, archive and
timeline. A shared-client fix preserves browser-generated multipart boundaries, and
binary downloads share authentication and refresh handling. Dashboard/sidebar links
were added. No AI/RAG or SOAP feature is claimed complete.

Migration `h1d2e3f4a567` was applied to `carelink_test` after backend test success,
then `carelink_dev`. Both have TLS, the same Alembic head, and clean drift. The
combined database-backed patient-record/history suite passed **21/21** against
`carelink_test` (one Starlette/httpx deprecation warning), including migration from
the appointment head through `h1d2e3f4a567`. Frontend `npm run check` reported
0 diagnostics, lint passed, **31 tests passed**, and `npm run build` passed. Build
retains the existing Three.js >500 KB warning. No authenticated browser acceptance
was performed in this pass.

Remaining work: select zero-cost durable private object storage; the current local
file store is suitable only for development and Render's ephemeral filesystem cannot
retain records. SOAP/report lifecycle and Qdrant ingestion/RAG remain pending. Keep
credential rotation, browser acceptance, hosting eligibility, Astro advisories and
other release gates documented; they do not block authorized synthetic local work.

## Day 03 historical verification — Phase 3.7 (2026-12-08)

Frontend checks passed (9 tests); Ruff, formatting, pip check and Alembic drift check passed. Neon test connectivity passes DNS, TCP 5432, TLS 1.3 and SELECT 1. Full backend regression against `carelink_test`: **149 passed, 18 warnings** in 560.46 seconds. The integration marker is registered in `apps/api/pyproject.toml`. The earlier 155 figure counted collection-output lines rather than test nodes; pytest collection confirms 149 tests. The warnings are the existing Starlette/httpx TestClient deprecation and related upstream warnings.

## UI rendering redesign — 2026-12-07 verification

- Consolidated shared dark tokens and Tailwind in premium.css; removed conflicting page-global light/legacy styles. BaseLayout and WorkspaceLayout now supply consistent page structure and viewport metadata.
- Rebuilt homepage; restyled login/registration without replacing their authentication handlers. All three role dashboard routes still import the single components/Dashboard.astro.
- Added shared SVG icons, responsive feature workspaces, doctor form completion/cancel controls, safe API-text escaping, admin table pagination and professional-details/decision dialog.
- Replaced eager WebGL component with lazy atom/electrons, DNA, cross, molecular network and particles. Capped DPR at 1.5, paused offscreen/hidden rendering, retained reduced-motion/fallback paths and resource disposal.
- Confirmed risks corrected: CSS cascade conflicts, missing feature-page metadata, hidden mobile navigation, unbounded API waits and uncaught admin decision failures. The original intermittent white-screen report was not reproduced; no claim that every historical cause is known.
- Automated: npm run check (0 errors/warnings), lint, test (9 passed), build all passed. No backend changes in this redesign. Three.js lazy chunk is 531.59 kB versus previous 584.08 kB; size warning remains.
- Browser: dev homepage/auth/discovery/detail and signed-out protected routes inspected. All ten routes checked at 1280x720 and 390x844 with dark backgrounds and no horizontal overflow. Desktop screenshots captured at 1440x900; visible WebGL observed on homepage/auth. Public discovery returned API data. Screenshots were displayed in the chat.
- Limits: protected dashboards, doctor save and admin decisions were not retested in an authenticated session. Production preview port timed out despite reporting listening. Full acceptance remains pending those checks; automated success is not full visual/functional verification.
- Manual remaining checks: sign in separately as synthetic patient, doctor and admin; hard reload each role route at 1440x900, 1280x720 and 390x844; save/cancel doctor edits; approve/reject a disposable pending synthetic doctor with reason; verify logout/session expiry and browser console. Repeat on production preview after local connectivity is restored.

## Historical roadmap from the supplied plan (schedule superseded)

Windows are relative planning estimates, not calendar commitments. One developer,
approximately 6-8 weeks in the original proposal. Dates are now superseded by the
December 4-17 sprint in 14_DAY_SPRINT.md. Each phase
depends on the previous one; testing/security/documentation continue throughout.

| Phase | Workstream / proposed window | Acceptance gate | Status |
| --- | --- | --- | --- |
| 01 | Foundations & kickoff / week 1 | Repeatable local start, frontend/API health check and baseline tests/CI | Frontend/API and database connectivity verified; remaining foundation gates pending |
| 02 | Identity, profiles & access / weeks 1-2 | Role portals, verified doctors, forbidden clinical/AI access denied | Models/migrations complete; registration in Phase 2.2; remaining identity/access pending |
| 03 | Discovery & booking / weeks 2-3 | Book/cancel/reschedule, concurrency and overlap protection, role boundaries; Astro verdict | Not started |
| 04 | Records, documents & SOAP / weeks 3-4 | Authorized history, private uploads, one signed report per completed visit, immutable content/addenda and patient download | Not started |
| 05 | Qdrant & RAG / weeks 4-5 | Correct patient retrieval, update/delete propagation, idempotent rebuild, no cross-patient leakage | Not started |
| 06 | Doctor-only AI / weeks 5-6 | Four grounded features, valid citations/not-found, structured SOAP, no automatic signing | Not started |
| 07 | Validation & hardening / weeks 6-7 | CI green, 30+ Q&A evaluation, hit@k, 10 manual checks, no observed leaks/critical defects, agreed quality targets | Not started |
| 08 | Deployment & handover / weeks 7-8 | HTTPS deployment, smoke/recovery checks, full journey demonstrated, docs and lead approval | Not started |

## Completed in Phase 1.1 repository setup

- [x] Read all 14 brief pages and all 6 phasing-plan pages; inspect rendered pages.
- [x] Store both originals in docs; copy the provided phasing plan without modifying it.
- [x] Preserve full page-by-page extracts and hashes in ignored docs/private.
- [x] Create AGENTS.md and CLAUDE.md with requirements, boundaries and workflow rules.
- [x] Create monorepo placeholders for frontend, backend, tests, scripts and infrastructure.
- [x] Create README.md, .gitignore and .env.example.
- [x] Create phase tracker and ADR index, template and initial decisions.
- [x] Preserve existing .venv; verify Python 3.12.10 and Node.js 24.19.0.
- [x] Exclude confidential PDFs/extracts, environments and conventional secret paths from Git.

## Phase 01 acceptance checklist

- [ ] Kickoff/reviewer agreement, schedule, availability and deployment ownership.
- [x] Backend framework initialization and API health check (Phase 1.2).
- [x] Frontend framework initialization and frontend health check (Phase 1.3).
- [x] Backend Ruff and pytest configuration and baseline tests (Phase 1.2).
- [x] Frontend lint/test configuration and baseline tests (Phase 1.3).
- [x] SQLAlchemy/Alembic infrastructure and separate Neon development/test databases.
- [x] Direct PostgreSQL connectivity and both database integration tests.
- [ ] Confirm live PostgreSQL readiness endpoint and migration execution; approve PostgreSQL 18 deviation.
- [x] Qdrant Cloud connectivity, backend lifecycle and vector readiness endpoint.
- [x] Five Qdrant configuration/readiness unit tests.
- [ ] Isolated live Qdrant integration tests and supporting storage/queue services.
- [ ] Repeatable dependency startup; Docker deferred by user instruction.
- [ ] CI setup; no GitHub push or external execution authorized here.

The source plan includes these activities in Phase 01; ADR 0001 records why they
remain pending rather than being implemented or marked complete.

## Decisions and open questions

- Accepted constraints: native Windows, zero budget, synthetic data only, free cloud
  Groq LLM only for the MVP, Astro-only frontend, no GitHub push. See ADRs 0001-0003 and 0006.
- Supervisor-selected deployment: Render (FastAPI) and Vercel (Astro).
- Neon PostgreSQL 18.7 differs from the brief’s PostgreSQL 16 requirement; record an ADR and obtain approval.
- Rotate any database credentials previously disclosed; keep credentials only in ignored local configuration or approved hosting secrets. Confirm rotation before committing.
- Before AI work: verify Groq free-tier access and the configured model, usage limits,
  structured output/SSE support and synthetic-data handling. No credentials needed now.
- Before access implementation: agree appointment-linked access lifecycle, admin
  provisioning, retention and deletion requirements.
- Before evaluation: agree measurable retrieval/answer quality targets.
- Before deployment: validate supervisor-selected Render/Vercel eligibility; do not assume free hosting
  for the entire planned stack or enable billing to meet the roadmap.
- The brief names specific Claude models and stack versions; treat them as source
  proposals to validate when implementation is authorized, not verified availability.

Repository setup is complete; remaining foundation and deployment gates are tracked below.

## Phase 1.1 verification record

Passed 15 Git exclusion checks and verified 11 required documentation/configuration
files remain Git-visible and free of trailing whitespace. Both PDFs are byte-identical
to the supplied originals; all 20 pages have nonempty extracts. The Git index is
empty (no pre-existing commits or tracked confidential data), and git diff --check
passes. Temporary rendered previews were removed after inspection.
No runtime feature tests apply to this documentation-only
setup. No services were provisioned, no packages installed and nothing pushed.

## Update log

| Date | Done | Next | Blockers |
| --- | --- | --- | --- |
| 2026-12-03 | Requested Phase 1 repository foundations and source review | Agree the next Phase 1 runtime increment | No blocker for this subset; runtime/provider/deployment decisions remain open |
| 2026-12-03 | FastAPI and Astro foundations; Neon and Qdrant Cloud connected; 23 backend tests passed | Close remaining foundation gates and create local Git checkpoint | PostgreSQL version approval, live readiness, isolated Qdrant tests, storage/queue, CI and deployment security |

## Phase 1.2 backend initialization - complete

Authorized scope: FastAPI, Pydantic Settings, development CORS, health endpoint,
Swagger/OpenAPI, pytest/httpx and Ruff in the existing Python 3.12.10 environment.

- [x] Modular application factory, configuration, router and typed health response.
- [x] pyproject.toml and installed runtime/dev dependencies; resolved version snapshot.
- [x] Root .env settings with process overrides and explicit CORS origins.
- [x] GET /api/v1/health returns HTTP 200 and {"status":"ok"}.
- [x] Swagger /docs and OpenAPI /openapi.json respond over local HTTP.
- [x] All 11 automated tests passed; Ruff lint and formatting checks passed.
- [x] pip check: no broken requirements.
- [x] Uvicorn started on 127.0.0.1:8000; health/docs/OpenAPI/CORS verified; server stopped.
- [x] README, environment example, agent instructions and ADR updated.

One upstream Starlette warning deprecates its httpx-based TestClient in favor of
httpx2. The requested httpx is retained; tests pass. Package download DNS and local
HTTP initially failed inside the sandbox; approved network-capable retries succeeded.
No remaining blocker. No Docker, WSL, paid services, auth, database, booking, RAG or
AI added; no GitHub push. Stop here; later milestones are not started.

Full file inventory, commands and results: PHASE_1_2_REPORT.md.

## Phase 1.3 - complete for local development

Astro 5 Node SSR, strict TypeScript, Tailwind, native components and health states implemented. Five frontend tests and 11 backend tests pass; lint, type checks and production build pass. Edge verified actual FastAPI connectivity, loading/disconnected/retry recovery and 390/1440px layouts. No forbidden frontend frameworks or business features added. Six dependency advisories remain in the required Astro 5 tree (one critical, four high, one low); public deployment is blocked pending an approved upgrade. No deployment or push performed. See PHASE_1_3_REPORT.md.

## Phase 1.4 - database connectivity and integration tests passed

SQLAlchemy 2/psycopg, centralized secret configuration, lifespan engine and request
sessions, declarative base, Alembic environment and /api/v1/ready implemented.
No business tables or migration revisions were reported.

- [x] Provision separate Neon development and test databases (carelink_dev and carelink_test).
- [x] Configure root .env privately with psycopg URLs and TLS settings.
- [x] Verify live development database SELECT 1.
- [x] Verify PostgreSQL integration query and transaction rollback tests.
- [x] Resolve initial hostname placeholder and authentication errors.
- [x] Latest regression run: both PostgreSQL integration tests passed.
- [ ] Confirm live /api/v1/ready returns HTTP 200 after credential correction.
- [ ] Verify Alembic against live infrastructure; document migration status.
- [ ] Record PostgreSQL 18.7 deviation from PostgreSQL 16 and obtain supervisor approval.

The earlier 16-pass/2-skip result and missing local PostgreSQL blocker are superseded
by the managed Neon setup. The initial version assertion failed on server version
180007 (18.7); the latest test run passed. The exact test edit was not inspected.
The Phase 1.4 report should be reconciled with these latest results. The full gate
remains open until the outstanding checks and approval are resolved.

## Phase 1.5 - Qdrant Cloud backend integration verified

- [x] Provision Qdrant Cloud cluster and configure backend-only credentials.
- [x] Verify live get_collections call (zero collections, as expected).
- [x] Add qdrant-client dependency and validated Qdrant settings.
- [x] Add app/services/vector_store.py and app/routers/vector_health.py.
- [x] Integrate Qdrant client initialization and cleanup into FastAPI lifespan.
- [x] Verify live GET /api/v1/vector/ready returns status ready and vector_database connected.
- [x] Pass five mocked Qdrant tests: invalid URL, invalid timeout, missing config,
  ready, unavailable.
- [ ] Add isolated live Qdrant integration tests.
- [ ] Confirm .env.example and README reflect the manual changes; create completion report.
- [ ] Configure remaining storage and background-job infrastructure.

No patient collections, embeddings, RAG ingestion, retrieval or chatbot features
have been implemented. PostgreSQL remains the source of truth. Future retrieval
must enforce authorized patient_id filtering. No paid resources or pushes reported.

## Active schedule update - December 3, 2026

14-day sprint: December 4-17 inclusive. Target deployment: December 17, 2026,
Asia/Karachi. Supervisor-selected Render backend and Vercel frontend; managed
PostgreSQL/Qdrant. Daily tasks, dependencies, gates and original-brief mapping are
in 14_DAY_SPRINT.md; that schedule supersedes historical week estimates above.

The schedule remains active. Latest Day 1 foundation evidence supersedes the earlier
blocked database status: Neon and Qdrant connectivity verified, 23 backend tests
passed, 5 frontend tests passed in the previous run. Close remaining foundation
gates before advancing to authorized Phase 2 work. Future daily rows are planned.
Open blockers B1-B10 in the sprint plan include Astro advisories, hosting eligibility,
DB connectivity, durable storage/ingestion, LLM access, deployment source permissions
and outstanding brief requirements. These gates remain open until evidenced closed.
Security and automated tests are daily work. No patient-level access/citation/doctor
approval/privacy shortcuts. No spending or GitHub pushes reported; Neon and Qdrant
Cloud resources have now been provisioned.

## Groq provider decision - December 3, 2026

Groq free tier selected as sole MVP LLM provider. ADR 0006 supersedes ADR 0002;
Ollama/Claude integration removed from active scope. Model configurable; key blank
and backend-only. Sprint Days 8-12 cover provider-independent generation, streaming,
bounded timeout/429 retries, capability-aware JSON and failure-path tests. No AI
code or SDK added now. B7 remains open for Groq account/model/quota/retention evidence.
Groq API integration remains pending. PostgreSQL connectivity is verified; remaining
version approval, Astro security and hosting blockers are still open.


## Day 1 checkpoint - December 3, 2026

| Verification | Latest reported result |
| --- | --- |
| Backend pytest | 23 passed, 0 failed, 0 skipped; 1 warning (11.02s) |
| PostgreSQL live integration | 2 passed |
| Qdrant unit tests | 5 passed |
| Qdrant live readiness | Connected |
| Frontend tests (Vitest) | 5 passed in previous Phase 1.3 run |
| Ruff format | 5 files reformatted, 16 unchanged |
| Ruff lint | All checks passed |
| pip check | No broken requirements |

One Starlette/httpx deprecation warning remains. Re-run regression tests after
formatting and before committing. These results are based on developer-reported
terminal output, not an independent repository inspection.

### Current architecture and budget

Astro 5 (no React) + Tailwind; FastAPI/Python 3.12; Neon PostgreSQL 18.7;
Qdrant Cloud; Groq free-tier API planned as the sole LLM; Render backend and
Vercel frontend planned. Native Windows development using VS Code and Codex.
Zero-cost development target; no additional spending reported. Deployment target:
December 17, 2026. No deployment completed.

### Remaining foundation and deployment gates

- [ ] Confirm live PostgreSQL readiness and Alembic verification.
- [ ] Document PostgreSQL version deviation and obtain supervisor approval; confirm other brief deviations.
- [ ] Add isolated Qdrant integration tests and reconcile Phase 1.4/1.5 reports.
- [ ] Resolve six reported Astro 5 advisories before public deployment.
- [ ] Configure durable object storage, background ingestion/queue, repeatable startup and Docker Compose (deferred, not waived).
- [ ] Configure CI and verify Render/Vercel hosting eligibility, deployment adapters and permissions.
- [ ] Confirm secret rotation and Git exclusions; review staged files; create local Git commit.
- [ ] Confirm kickoff, access policy and remaining requirements with supervisor.

### Next development milestone

Phase 2: authentication, user models and migrations, secure password hashing,
JWT access/refresh tokens, patient/doctor registration, restricted admin provisioning,
role-based access control and doctor verification. Start after applicable foundation
gates are closed or explicitly deferred by the project lead; test authorization
and failure paths alongside implementation.

## Day 02 — December 4, 2026

### Completed
- User, patient and doctor database models.
- PostgreSQL migrations applied.
- Secure registration with Argon2id password hashing.
- JWT access token authentication.
- HttpOnly refresh cookies and token rotation.
- Refresh token replay detection and session revocation.
- CSRF origin validation.
- Role-based access control.
- Modern Astro login and registration pages.
- Interactive Three.js medical animation.
- Patient, doctor and admin dashboard foundations.
- Browser authentication and session persistence.
- CORS configuration and regression test corrections.
- Backend and frontend dependency lockfiles updated.

### Verification
- Backend: 121 tests passed.
- Frontend: 5 tests passed.
- Astro diagnostics: 0 errors and 0 warnings.
- Frontend lint: passed.
- Production build: passed.
- Python dependency check: passed.
- Alembic revision: 67f8c623a05f (head).
- Development cost: $0.

### Phase 3.1 hardening (December 6, 2026)
- Refresh cookie Max-Age and database expiry derive from one 7-day constant.
- Cross-tab refresh rotation uses a short-lived local lock and BroadcastChannel.
- API-level login, refresh, logout, CSRF-origin, cookie and inactive-user tests added.
- Render/Vercel production cookies use Secure + SameSite=None; Origin checks remain mandatory for POST auth routes.
- Neon hostname resolution was temporarily unavailable, then recovered without URL changes: DNS alias resolution, TCP 5432 and credential-safe `SELECT 1` passed.
- Browser Web Locks now serialize refresh rotation where supported; BroadcastChannel/local-lock coordination remains the fallback.
- Development cookies use `SameSite=Lax` because local HTTP cannot use `Secure`, and Lax is compatible with localhost navigation. Production uses `SameSite=None; Secure` for cross-site Vercel/Render requests.
- `SameSite=None` remains subject to browser third-party-cookie policy. A same-origin Vercel proxy is the preferred deployment fallback; it is not implemented yet. Origin validation remains required for CSRF protection.

### Verification
- Full backend suite: **123 passed, 1 existing Starlette/httpx warning** (410.20s).
- Neon integration tests passed after DNS recovery; refresh cookie `Max-Age=604800` matched the database seven-day expiry in API tests.
- Ruff lint and format checks passed. Frontend tests, Astro diagnostics and production build remain to be rerun after the browser-lock change.

### Outstanding
- Validate cookie behavior on actual Vercel and Render deployed origins.
- Shared rate limiting remains required if Render uses multiple workers.
- Existing Astro dependency security advisories.
- Three.js bundle size optimization.
- Starlette TestClient deprecation warning.

### Status
Phase 3.1 authentication hardening implemented locally. Production-origin cookie and deployment verification remain pending.

## Phase 3.2 doctor profile management (December 7, 2026)

- Added authenticated `GET /api/v1/doctors/me` and `PATCH /api/v1/doctors/me`.
- Pending doctors can manage only their own editable profile fields; verification
  status, role, user ID, license, ratings and other protected fields are read-only.
- Added nullable `doctor_profiles.specialization` through additive Alembic revision
  `8e3f1a7b2c4d`; migration upgrade and metadata parity were verified in an isolated
  schema on `carelink_test`.
- Validation rejects unknown/protected fields, negative values, duplicate or invalid
  consultation types and overlong profile values. No admin verification or discovery
  behavior was added.

Verification: Ruff passed; 26 affected model/profile integration tests passed with
one existing Starlette/httpx warning. Existing register.astro and Untitled-1.ipynb
were left untouched.

## Phase 3.3 admin doctor verification (December 7, 2026)

- Added admin-only `GET /api/v1/admin/doctors` with status filtering and bounded
  pagination, `GET /api/v1/admin/doctors/{id}`, and verify/reject decision endpoints.
- Verification decisions lock the doctor row, allow only pending-to-verified or
  pending-to-rejected transitions, require a rejection reason, and write an audit
  record containing doctor ID, admin ID, decision, reason and timestamp.
- Added additive migration `9b7c4d2e1f00` for the audit table. Revisions through
  `9b7c4d2e1f00` were applied successfully over TLS to both `carelink_test` and
  `carelink_dev` after database-name guards.
- Added `scripts/create_synthetic_admin.py`, which prompts interactively and never
  hardcodes or prints a password. It is local-only; public admin registration remains
  unavailable.

Verification: admin verification integration tests **4 passed**; previous Phase 3.2
model/profile tests remain passing. Ruff lint and formatting passed. Admin verification,
public discovery and doctor profile verification-policy workflows remain separate future
features; protected profile fields cannot alter verification status.

## Phase 3.4/3.5 doctor discovery (December 7, 2026)

- Added public `GET /api/v1/doctors` and `GET /api/v1/doctors/{id}`.
- Queries join active doctor accounts and expose only verified profiles. Pending,
  rejected and inactive doctors return no directory result or a generic 404 profile.
- Added case-insensitive name search, specialization/city/gender filters, fee range,
  minimum experience, consultation-type filtering, deterministic name/UUID sorting and
  bounded pagination. Public schemas exclude license numbers and user account data.
- Added discovery index migration `a1c2d3e4f500`; it was applied over TLS to both
  `carelink_test` and `carelink_dev` after database-name guards.

Verification: discovery integration tests **8 passed**; Ruff lint and formatting passed.
The existing `/doctors/me` and PATCH routes remain unchanged. Frontend discovery and
booking are not implemented yet.
## Phase 3.6 — Doctor management and discovery frontend (verified)

Added Astro doctor profile, admin verification and patient discovery/detail routes with dashboard navigation, API integration, loading/error/empty states and discovery query tests. Verification: `npm run check` (0 errors/warnings), `npm run lint`, `npm run test` (7 passed), and `npm run build` passed. The existing Three.js bundle-size warning remains. Appointment booking remains out of scope.

## Phase 4.1 — Appointment database foundation (December 8, 2026)

- Added appointment, weekly doctor availability and date-specific availability
  exception models. Appointment instants use timezone-aware UTC columns and retain
  the IANA scheduling timezone; statuses and consultation types are constrained.
- Added creation/update and cancellation metadata, restrictive appointment foreign
  keys, indexes, duration/time-order checks and availability uniqueness.
- Added PostgreSQL GiST exclusion constraint `ex_appointments_doctor_active_overlap`
  (with `btree_gist`) so overlapping requested, confirmed or in-progress
  appointments for one doctor are rejected, including concurrent transactions.
- Alembic revision `b4d5e6f7a801` was applied to `carelink_test` first and then
  `carelink_dev`; both upgrades completed successfully over TLS.
- Focused integration tests: **2 passed** (overlap constraint and concurrent race).
  Ruff lint/format and model import checks passed. No endpoints or frontend changes.

At the end of this foundation milestone, appointment APIs and frontend workflows
were still deferred; they were subsequently delivered and verified in Phases 4.2-4.7.

## Phase 4.4/4.5 — Appointment booking and conflict protection (December 8, 2026)

- Added patient-only `POST /api/v1/appointments` with session-derived patient
  identity, verified/active doctor checks, server-side slot revalidation, timezone
  normalization, duplicate-patient overlap checks and HTTP 409 conflict handling.
- Added role-scoped `GET /api/v1/appointments` and `GET /api/v1/appointments/{id}`
  with bounded pagination and privacy-preserving ownership filters.
- Booking relies on the existing PostgreSQL GiST exclusion constraint for atomic
  concurrent doctor conflict protection and rolls back failed commits.
- At this milestone, lifecycle transitions and frontend work were still deferred.

Initial verification used model-level tests only. The API-level booking,
ownership and concurrency matrix was added in the follow-up described below.

Booking verification in `apps/api/tests/test_appointment_booking.py` covers
successful booking/privacy, past/blocked/unavailable slots, unverified doctors,
role rejection, patient/doctor ownership, duplicate patient overlap, bounded list
filtering and synchronized concurrent same-doctor and same-patient requests.
**9 tests passed** along with 2 appointment model tests against `carelink_test`.
Concurrent patient overlap testing exposed the missing database-level patient
constraint; migration `d6f7a8b9c012` adds it. Read-only pre-migration checks found
no existing patient overlap groups. The migration was applied to test first, then
development; both report head `d6f7a8b9c012` and no Alembic drift. Ruff lint and
format checks passed. Optional Qdrant shutdown is guarded when no client exists.

## Phase 4.2/4.3 — Availability APIs and slot generation (December 8, 2026)

- Added verified-doctor-owned weekly availability CRUD and date-specific exception
  management under `/api/v1/doctors/me/availability`.
- Added IANA timezone and time-range validation, overlap protection, bounded public
  date-range slot generation at `/api/v1/doctors/{id}/slots`, and filtering for
  active verified doctors, blocked periods, existing active appointments, past
  slots and consultation type.
- Added configurable 5–240 minute slot duration with additive migration
  `c5e6f7a8b901`, applied to test before development. No appointment booking
  endpoints or frontend changes were added.

Verification: Ruff lint/format passed; focused appointment, profile and discovery
regression tests **24 passed** with one existing Starlette/httpx warning. Alembic
revision `b4d5e6f7a801` remains current with no migration required.

## Phase 4.6 verification

- Lifecycle API tests: 19 passed; existing appointment/booking tests: 13 passed.
  Initial lifecycle fixture import errors were corrected and all lifecycle cases rerun.
- Tested permitted/forbidden transitions, terminal states, cancellation metadata
  and rebooking, authorization, time validation and concurrent duplicate confirmation.
- Locked lifecycle reads now refresh previously loaded ORM state; doctor
  cancellation requires verification.
- Migration `e7a8b9c0d123` applied test-first, then development after tests passed.
  Both database heads verified with no Alembic drift. Ruff lint/format and diff
  whitespace checks passed. Existing Starlette/httpx warning remains.
- At that point, injected database rollback and unrelated verified-doctor ownership
  tests remained. Both were covered by the subsequent lifecycle follow-up recorded
  below.

## Phase 4.7 frontend integration

- Added typed appointment API helpers and patient appointment listing/cancellation
  at `/patient/appointments`.
- Added doctor weekly availability management at `/doctor/availability` with real
  API CRUD, duration and timezone fields, loading and error feedback.
- Frontend checks: Astro diagnostics 0, lint passed, tests **9 passed**, production
  build passed. Authenticated browser verification remains pending.

- Added patient doctor-detail slot selection and booking flow, doctor appointment
  action workspace, typed appointment helpers, and dashboard navigation links.
- Added appointment frontend tests. Latest checks: lint passed, **11 tests passed**,
  and production build passed. Astro check reports two unused-variable warnings in
  inline scripts; authenticated browser testing remains pending.

- Completed the doctor calendar view selector, patient slot booking conflict refresh,
  duplicate submission guard, lifecycle action confirmations, timezone formatting,
  and expanded appointment tests.
- Final frontend checks: Astro check 0 errors/warnings/hints, lint passed, **13 tests
  passed**, and production build passed. Authenticated browser acceptance remains
  pending because no test credentials were available.

Lifecycle coverage completed: database-failure rollback and unrelated verified-doctor
ownership tests now pass. The combined lifecycle, booking and appointment regression
suite passed **34 tests** against `carelink_test`; Ruff lint/format and diff checks
passed. Migration `e7a8b9c0d123` is applied to both databases with verified heads
and no drift. The existing Starlette/httpx warning remains.

### Phase 4.7 authenticated acceptance fixes (December 8, 2026)

- Protected API calls now share session restoration; expired 401 sessions route to
  sign-in. Same-tab refresh is single-flight. Cross-tab refresh uses Web Locks and
  an in-memory BroadcastChannel handoff; refresh fails closed if Web Locks are
  unavailable, and access tokens are not persisted. Login and API requests use
  `credentials: include`.
- Cookie review: development is host-only, HTTP-compatible, `SameSite=Lax`,
  `HttpOnly`, path `/api/v1/auth`, and uses the same max-age as the refresh session.
  The API URL follows the frontend hostname (`127.0.0.1` stays `127.0.0.1`).
  Production remains `Secure; SameSite=None` for cross-site Vercel/Render requests;
  browser third-party-cookie blocking remains a deployment risk. CORS uses explicit
  origins and `allow_credentials=True`.
- The API intentionally returns the same generic 401 for missing and invalid/revoked
  refresh cookies. Source review found the old no-BroadcastChannel branch skipped
  locking and the lock branch always submitted another rotation; coordination now
  serializes rotations and can reuse a currently valid peer JWT. Logs alone cannot
  prove which cookie condition caused the originally observed 401.
- Doctor appointments now render a month grid, seven-column week schedule and
  24-hour daily timeline, with date navigation, timezone-aware appointment cards,
  detail dialogs and status-permitted lifecycle actions. Patient booking now has a
  monthly date calendar, real available-slot loading, UTC payload conversion,
  confirmation, duplicate-submit protection and 409 slot refresh. Doctor schedule
  editing and blocked-period creation/removal use the existing APIs; exception wall
  times are converted in the chosen IANA timezone and DST gaps are rejected.
- Frontend verification: `npm run check` **0 errors/warnings/hints**;
  `npm run lint` passed; `npm run test` **26 passed**; `npm run build` passed
  (existing Three.js chunk-size warning remains). Tests cover login/session restore,
  authenticated appointment calls, serialized two-tab refresh, expired-session
  redirect, API payloads/actions, calendar ranges, availability CRUD/blocked-period
  contracts and timezone/DST conversion.
- Backend cookie-attribute test: **1 passed**; Ruff lint/format passed. The live
  login/refresh integration test could not start because `carelink_test` hostname
  resolution failed. Actual browser network inspection and authenticated login,
  navigation, hard reload, mobile and cross-tab acceptance remain pending: no browser
  automation surface or synthetic test credentials were available in this run.

### Phase 4.7 security verification (December 9, 2026)

- Added database diagnostic redaction for credential-bearing connection URLs and
  secret-valued fields. Unhandled SQLAlchemy failures now return a generic 503 and
  log only the exception class; pytest failure reports sanitize URL/secret fields.
- Added regression tests for diagnostic sanitization and ensuring database failure
  responses/logs contain no synthetic credentials.
- Refresh coordination now requires Web Locks. With locks present, requests are
  serialized and a valid in-memory token can be handed off through BroadcastChannel.
  If Web Locks are unavailable, refresh fails closed before sending the cookie;
  this avoids unsynchronized rotation. Same-tab single-flight remains in place.
- Backend non-integration auth/database tests: **37 passed, 5 integration tests
  deselected**, one existing Starlette/httpx deprecation warning. The targeted live
  login/refresh integration test still fails during fixture setup because the test
  database hostname does not resolve; no live database authentication result is
  claimed. Ruff lint/format passed for all changed backend files.
- Frontend: `npm run check` 0 errors/warnings/hints; lint passed; **26 tests passed**;
  build passed with the existing Three.js chunk-size warning. Tests include fail-closed
  behavior when Web Locks are unavailable.
- Authenticated browser verification and live `carelink_test` login/refresh remain
  blocked pending browser access/test credentials and restored test-database DNS.

## Day 05 — Phases 5.2–5.5 API completion (December 10, 2026)

Reused typed `/api/v1/patients/me/history` GET/POST and PATCH/DELETE by item ID
for conditions, allergies, current/previous medications, surgery, family history,
lifestyle and vaccinations. Filter lists with `kind`; DELETE soft-archives and
retains existing authorship and audit snapshots. Added GET `/patients/me/medical-profile`,
`/patients/me/history/overview` (profile and active category counts), and
`/patients/me/history/{item_id}`. Identity comes from authentication; patient
ownership and RBAC are enforced on reads and writes. Invalid merged PATCH values
now return sanitized HTTP 422 instead of an unhandled validation exception.

Verification: `test_patient_records.py`: **14 passed**, one existing Starlette/httpx
warning, 392.17 seconds against carelink_test. Seven new parameterized category
cases cover CRUD, date validation, overview/profile, current-to-previous medication,
soft archive, role restrictions and cross-patient read/update/delete denial.
Targeted Ruff lint/format and git diff --check passed. No schema changes or new
migration required; existing g9c0d1e2f345 history schema and later h1d2e3f4a567
head retained. Alembic drift was not rerun because model metadata is unchanged.
No frontend changes in this batch. Existing deployment blockers remain deferred
and documented above; no implementation blocker for these APIs.

## Day 05 — Phases 5.6–5.7 consultation and doctor access (December 10, 2026)

Added typed consultation endpoints: `POST /api/v1/appointments/{appointment_id}/consultation` for the assigned verified doctor on completed appointments, `GET /api/v1/patients/me/consultations` for patients, and `GET /api/v1/patients/{patient_id}/consultations` for verified doctors linked by an appointment. Duplicate and non-completed consultation creation returns a clear conflict. Doctor reads remain read-only; patient identity is derived from authentication.

Introduced shared appointment-link authorization in `app/services/clinical_access.py` for reuse by future SOAP and AI access checks. Added consultation response schemas and integration coverage for creation, patient access, authorized doctor access, unrelated doctor rejection, duplicate prevention and existing history isolation. No migration was required. Ruff checks passed; the isolated consultation rerun is the remaining verification command after the final test-fixture correction.

## Day 06 — Medical document management backend (December 10, 2026)

Extended private patient documents with category, original filename metadata and
processing status (`processed`, `needs_review` for scanned PDFs, or `failed`). Added
patient-owned retrieve, edit and archive operations alongside existing upload, list
and authenticated download routes. Uploads remain limited to validated PDF/PNG/JPEG
content and configured size limits; PDF text is stored in PostgreSQL when extractable,
while scanned PDFs are explicitly marked for review rather than reported as extracted.
Doctor metadata/download access continues to require a verified doctor linked through
an appointment and uses the shared clinical access helper.

Migration `i2e3f4a5b678` followed `h1d2e3f4a567`, was applied to `carelink_test` first,
then `carelink_dev`. The document integration suite had 14 passing tests after the
migration-head assertion was updated; one Starlette/httpx deprecation warning remains.
Ruff lint/format, Alembic drift (`No new upgrade operations detected`) and diff checks
passed. No frontend or embedding work was added. Durable object storage remains a
release blocker because local storage is ephemeral on Render.

## Day 05/06 frontend integration (December 10, 2026)

Added patient routes `/patient/medical-history` and `/patient/documents`, plus
`/doctor/patient-records?patient_id=...`. Patient history uses real authenticated
history APIs with category tabs, archive actions and timeline-ready data. Document
management supports PDF/PNG/JPEG selection, category/search filtering, upload status,
processing indicators including `needs_review`, authenticated download and archive.
Doctor records are read-only and load authorized history, document metadata and
consultation history through appointment-linked APIs. Dashboard navigation now links
these workspaces. Existing `/patient/records` remains available.

Frontend verification: `npm run check` 0 diagnostics, lint passed, **31 tests passed**,
and production build passed. Existing Three.js bundle-size warning remains. No
authenticated browser testing was performed in this pass. Upload progress is represented
by a disabled/loading status; streaming byte progress is deferred until the client
transport exposes upload progress. Durable private storage remains a release blocker.

## Frontend defect fix — medical history and document workflows (December 10, 2026)

Completed the missing patient history workflow. `/patient/medical-history` now has a
prominent Add record action, modal forms for all seven categories, category-specific
allergy and medication fields, real POST/PATCH/DELETE calls, edit/archive actions,
refresh after changes, active-record summary and consultation count. Session restoration
runs before loading and authenticated patients receive a clear private-record status.

`/patient/documents` now includes metadata editing, category search, download/archive
controls and explicit scanned-PDF processing status. Doctor patient records navigation
and authorized read-only data remain available through `/doctor/patient-records`.

Frontend verification: `npm run check` 0 diagnostics, lint passed, 31 tests passed,
and production build passed. Browser acceptance remains pending; the existing Three.js
bundle-size warning and durable private storage deployment blocker remain documented.

## Medical history logout regression fix (December 10, 2026)

The Add Record control now explicitly prevents default form behavior and event
propagation, opens the dialog locally, and never triggers navigation, logout or an
API refresh. Dialog close and save controls have explicit behavior. Added a focused
regression test for local dialog opening without submission/navigation. Authenticated
record loading continues through the shared session restoration and API client.

Frontend verification after the fix: Astro check 0 diagnostics, lint passed, **32
frontend tests passed**, and production build passed. The existing Three.js bundle
warning remains; authenticated browser verification is still pending.

## Authentication regression fix (December 10, 2026)

Root cause identified: local refresh-cookie security was derived solely from APP_ENV.
When a local HTTP frontend inherited a production-like environment, the refresh cookie
was marked Secure and omitted by the browser, causing `/auth/refresh` 401 and premature
sign-in redirects. Cookie security now follows the actual request scheme: HTTP local
requests use development-compatible cookie attributes, while HTTPS keeps Secure and
SameSite=None.

Added `initializeProtectedSession()` as the shared session entry point for WorkspaceLayout,
protected API requests, medical history, documents and doctor records. The existing
refresh promise, Web Locks and BroadcastChannel coordination remain shared, preventing
duplicate refresh rotations. Frontend verification: check 0 diagnostics, lint passed,
32 tests passed and build passed. Browser network verification remains pending because
no authenticated browser session was available in this run.

## Doctor patient-record workspace fix (December 11, 2026)

Added `GET /api/v1/doctors/me/patients`, returning unique patients linked through
the authenticated verified doctor's appointments with name and latest appointment.
The doctor patient-record page now lists and searches linked patients, supports direct
`patient_id` navigation, and loads authorized history, document metadata and
consultations after selection. Existing appointment-linked authorization remains the
backend gate. Frontend check/lint/test/build passed (32 tests); authenticated browser
acceptance remains pending.

## Doctor records workspace completion (December 11, 2026)

The linked-patient endpoint now includes latest appointment ID and status. The doctor
workspace renders responsive patient cards with selection state, name search and
appointment metadata. Selected records show complete history details, document
filename/category/processing status with authenticated download controls, and a
consultation timeline. A consultation form appears only for a completed eligible
appointment and posts through the existing appointment API. Appointment detail dialogs
now link directly to the patient records workspace.

Frontend checks: Astro check 0 diagnostics, lint passed, 32 tests passed and build
passed. Backend doctor router/schema Ruff checks and application startup passed. No
browser session was available for a second authenticated acceptance pass.
### Appointment start 409 investigation (December 11, 2026)

- Confirmed the backend rule: `start` is allowed only while the current UTC time is
  within the appointment's scheduled `[start_at, end_at)` window. The reported
  December 9 appointment is outside that window, so HTTP 409 is intentional.
- Updated the doctor appointment UI to omit executable `start` outside the window
  and show a disabled action with the exact availability explanation; backend
  authorization and lifecycle rules are unchanged.
- Frontend verification: `npm run check`, `npm run lint`, and `npm run test` pass
  (33 tests). Development database fixture creation is blocked by Neon DNS
  resolution (`getaddrinfo failed`); no credentials or connection strings were
  changed or printed. Browser fixture testing remains pending until connectivity
  is restored.
### Day 05/06 final acceptance retry (December 11, 2026)

- Windows DNS cache flush required elevation and was unavailable; `Resolve-DnsName`
  returned Neon records, but Python `socket.getaddrinfo` and psycopg still failed
  with `getaddrinfo failed`.
- No development appointment fixture was created and no database records were
  modified. Live start/complete/consultation and consultation-visibility checks
  remain blocked.
- Targeted backend run: 30 passed, 33 setup errors and 1 migration failure due to
  the database hostname resolution failure (not reported as a passing integration
  suite). Frontend: check 0 diagnostics, lint passed, 33 tests passed, build passed.
- Added `DAY_05_REPORT.md` and `DAY_06_REPORT.md`; README and sprint plan now record
  the verified frontend results and the outstanding Neon connectivity blocker.
### Consultation creation form fix (December 11, 2026)

- Doctor appointment details now pass both `patient_id` and `appointment_id` to
  patient records.
- Patient records loads the doctor's actual appointment list, filters to completed
  appointments, excludes appointments that already have consultation history, and
  provides a selectable appointment form. The form uses the backend fields
  `reason_for_visit` and `summary`, posts to the existing consultation endpoint,
  prevents duplicate submission and refreshes the timeline after success.
- Added regression coverage for a patient with completed and future appointments:
  only the eligible completed appointment is offered, and existing consultations
  are excluded.
- Frontend verification: check passed with 0 diagnostics, lint passed, 34 tests
  passed, and production build passed (existing Three.js chunk-size warning).
### Patient consultation history UI (December 11, 2026)

- Patient records now calls `/patients/me/consultations` and renders a read-only
  consultation timeline with date, doctor name (resolved through the existing
  public doctor profile API), reason, summary and appointment reference.
- Added an explicit empty state and retained authenticated workspace messaging;
  no sign-in prompt is shown for a restored patient session.
- Frontend verification: Astro check passed with 0 diagnostics, lint passed, 34
  tests passed, and production build passed. No database changes were made.
### Day 05/06 closeout retry (December 11, 2026)

- Medical history navigation now links directly to the records workspace and its
  consultation timeline. Authenticated workspace sign-in prompts are removed after
  session initialization.
- Python DNS still cannot resolve the Neon hostname (`getaddrinfo failed`), so the
  blocked backend history/documents/doctor-isolation regression could not be rerun
  successfully. No commit was created because the requested backend verification
  gate remains unmet.
- Frontend verification: check passed with 0 diagnostics, lint passed, 34 tests
  passed, and build passed. Remaining limitations: Neon DNS, authenticated browser
  acceptance, the existing Three.js bundle warning and deployment eligibility.
### Day 07/08 Batch 1 authentication and consultation fixes (December 11, 2026)

- Confirmed the recurring logout risk in the shared auth client: any refresh
  failure cleared the in-memory access token, including transient network/database
  errors. State is now cleared only for an explicit HTTP 401 refresh rejection;
  transient failures can retry without weakening expiry or revocation handling.
- Medical history navigation links to `/patient/records`, which renders the
  authenticated consultation timeline with doctor names, dates, appointment
  references and clinical details. Patient records remain read-only.
- Neon Python resolution remains unavailable (`socket.gethostbyname`/
  psycopg `getaddrinfo failed`). Targeted backend run: 30 passed, 20 setup errors;
  appointment authorization and patient-isolation live verification remain blocked.
- Frontend verification: check 0 diagnostics, lint passed, 34 tests passed, build
  passed. Existing Three.js chunk-size warning remains.
### Day 07/08 Batch 2 — preprocessing and embeddings (December 11, 2026)

- Added reusable medical text normalization, metadata-preserving 300-token chunks
  with 50-token overlap, lazy FastEmbed dense/sparse model loading, batching and
  graceful model failure handling. Configured `BAAI/bge-small-en-v1.5` (384 dense
  dimensions) and `Qdrant/bm25` without Qdrant indexing.
- Added isolated synthetic unit tests: 3 passed and 1 embedding-generation test
  skipped because FastEmbed/models could not be downloaded in the offline DNS
  environment. Ruff and `git diff --check` pass.
- Added `fastembed` to backend requirements. No database, frontend or credential
  changes were made. Actual model compatibility/dimension verification remains a
  blocker until package/model download connectivity is restored.
### Day 07/08 Batch 3 — Qdrant indexing and hybrid retrieval (December 11, 2026)

- Added idempotent Qdrant collection setup: dense `BAAI/bge-small-en-v1.5` vectors
  (384/COSINE), sparse BM25 vectors, and payload indexes for patient/source fields.
- Added deterministic point IDs, upsert/remove synchronization, source metadata,
  patient-scoped dense+sparse reciprocal-rank-fusion retrieval, PostgreSQL source
  revalidation callback and fail-closed authorization callback.
- Focused mocked tests: 3 passed. Ruff and `git diff --check` passed. No destructive
  collection reset or Qdrant indexing of live records was performed.
- Real FastEmbed/Qdrant integration remains blocked by package/model and service DNS
  connectivity; credentials were not exposed. Qdrant Cloud integration should be
  run only after connectivity is restored.
### Day 08 Batch 4 — Groq RAG backend (December 11, 2026)

- Added configurable Groq provider boundary with backend-only key handling,
  bounded timeout, streaming SSE parsing and generic rate/network errors.
- Added conversation/message models and un-applied Alembic migration
  `j3f4a5b6c789`; migration is intentionally not applied while Neon DNS remains
  unavailable.
- Added authenticated `/api/v1/chat/conversations` and streaming message endpoint,
  patient ownership/doctor appointment authorization, patient-scoped Qdrant hybrid
  retrieval, PostgreSQL source revalidation hooks, citations and explicit
  insufficient-context responses. Record text is treated as untrusted context.
- Focused mocked RAG/Qdrant tests: 6 passed. Ruff and `git diff --check` passed.
- Real Groq, FastEmbed, Qdrant and Neon integration remain blocked by connectivity;
  no keys or medical context were logged and no frontend was added.
### Day 08 Batch 5 — chatbot frontend and conversation history (December 11, 2026)

- Added `/patient/ai-chat` and `/doctor/ai-chat` Astro routes with authenticated
  conversation history, new-chat flow, streaming response rendering, stop/error/
  insufficient-context states and source citation text.
- Added `GET /api/v1/chat/conversations/{id}/messages` with conversation ownership
  enforcement. Existing doctor chat creation continues to require appointment-based
  patient access.
- Frontend verification: check 0 diagnostics, lint passed, 34 tests passed and
  production build passed. Focused backend RAG tests: 6 passed; Ruff and diff check
  passed.
- Migration `j3f4a5b6c789` remains unapplied because Neon DNS is unavailable. Live
  Groq, FastEmbed, Qdrant and database verification remain blockers; no keys or real
  patient data were used.
### Day 07/08 Batch 6 connectivity and integration gate (December 11, 2026)

- Windows `nslookup` reports the configured DNS server at `127.0.0.1` unavailable
  for PyPI and Groq; Python `socket.gethostbyname` also fails. This indicates a
  local DNS/network restriction (or Codex sandbox policy), not an application
  credential or Qdrant configuration error.
- Safe manual PowerShell recovery commands (administrator/network approval may be
  required): `ipconfig /flushdns`, `Get-DnsClientServerAddress`,
  `Set-DnsClientServerAddress -InterfaceAlias '<active adapter>' -ServerAddresses
  ('1.1.1.1','8.8.8.8')`, then `Resolve-DnsName pypi.org` and retry pip. Restore
  the original DNS settings afterward if required by the machine policy.
- Focused mocked/unit verification: 9 passed, 1 FastEmbed generation test skipped
  because package/models could not download. Ruff and `git diff --check` passed.
- FastEmbed model download, live Qdrant/Groq verification, migration
  `j3f4a5b6c789` application, and live indexing-hook verification remain blocked;
  no migration was applied and no credentials were printed.
### Day 07/08 Batch 6 integration acceptance (December 11, 2026)

- Network-approved execution restored DNS for PyPI, Hugging Face and Neon.
- FastEmbed 0.9.1 installed/available; actual BGE dense (384 dimensions) and BM25
  sparse embeddings generated successfully.
- Migration `j3f4a5b6c789` applied to `carelink_test`, focused verification passed,
  then applied to `carelink_dev`.
- Qdrant collection configuration verified; one synthetic point was indexed,
  hybrid-retrieved with patient isolation, and removed.
- Focused suite: 12 passed; Ruff and `git diff --check` passed.
- Groq key is not configured (`GROQ_API_KEY` absent), so live Groq responses and
  streamed chat acceptance remain blocked. No credentials or real patient data were
  used.
- Network-approved acceptance restored service DNS. FastEmbed 0.9.1 generated an
  actual 384-dimensional dense vector and BM25 sparse vector. Migration
  `j3f4a5b6c789` was applied to `carelink_test`, verified by the focused suite, then
  applied to `carelink_dev`.
- Qdrant collection configuration and reversible synthetic hybrid retrieval passed;
  one point was indexed, retrieved with patient filtering, then removed. A sparse
  vector conversion defect found during live verification was fixed and regression
  tests pass.
- Groq remains unconfigured (`GROQ_API_KEY` absent), so no live RAG response was
  generated. No fake responses or credentials were used.
Groq configuration now explicitly supports provider `groq`, configurable
OpenAI-compatible base URL, model and backend-only key. No key value was written
to the repository or retained from chat.
- Live acceptance completed with network-approved execution: Groq key/model were
  configured without exposing values; model listing returned 200 and a real
  synthetic completion succeeded. Existing synthetic backfill indexed 4 history
  records, 1 consultation and 1 processed document as 6 Qdrant chunks.
- Live RAG smoke test retrieved 6 patient-scoped sources with references and
  received a real Groq response. No response content or credentials were logged.
### Automatic indexing integration (December 11, 2026)

- Added durable `indexing_jobs` pending/failed queue and post-commit enqueue hooks
  for history create/update/archive, document upload/update/archive and consultation
  creation. PostgreSQL writes remain authoritative; indexing failures are isolated
  for retry.
- Migration `k4a5b6c7d890` applied to `carelink_test`. The patient-record regression
  run was interrupted after failures/hanging setup and requires follow-up before
  applying this migration to development. Ruff and diff checks pass.
### Day 07/08 blocker fixes (December 11, 2026)

- Patient AI 401 root cause fixed: streaming chat used raw `fetch` without the
  shared Bearer access token. `apiStream` now restores the session, sends the
  current token, refreshes once on 401 and preserves session state for provider or
  network failures. AI navigation links were added to patient and doctor dashboards.
- Automatic indexing now creates durable pending jobs after successful history,
  document and consultation writes, with row-locked processing and bounded retry
  support in `indexing_jobs.py`. Migration remains verified in test DB only;
  development migration and live worker execution remain pending after the prior
  patient-record regression hang.
- AI chat now separates user and assistant messages, preserves reopened history,
  renders escaped Markdown, exposes authorized source links, handles greetings
  without retrieval, shows streaming/error state, and derives conversation titles
  from the first question. Frontend verification: 34 tests, check, lint and build
  passed. Backend RAG/Qdrant/text focused verification: 10 passed.
- Frontend check/lint/test/build pass (34 tests). No auth bypass or credentials were
  introduced.
- AI acceptance persistence fix: assistant streams are now accumulated and saved
  with citations after completion; greeting responses are persisted immediately.
  Reopened conversations no longer show `[streamed response]`. Citation labels
  resolve to medical-history names or document titles when PostgreSQL records are
  available, while links remain authorization-scoped.
- Focused RAG/Qdrant regression: 6 passed. Automatic indexing now runs from FastAPI
  lifespan with configurable enable/interval settings (5-second default),
  independent sessions, row locking, FastEmbed and Qdrant synchronization. Focused
  worker tests: 2 passed. Live authenticated create/update/archive verification is
  still pending.
### Day 09 Batch 1 (December 11, 2026)

- Added doctor-only `POST /api/v1/appointments/{appointment_id}/pre-visit-summary`.
- Summaries combine non-archived structured history, prior consultations, processed
  documents and patient-scoped Qdrant retrieval, then request grounded JSON from Groq.
- Appointment ownership and verified-doctor authorization are enforced; outputs are
  marked AI-generated and requiring doctor review. Provider failures and invalid JSON
  return bounded 503 responses. Focused RAG tests: 3 passed; Ruff and diff checks pass.
- Indexing regression diagnosis: the first patient-record test does not reach its
  test body; the module fixture blocks during Alembic `j3f4a5b6c789` creation of
  `ix_conversations_user_patient` on Neon. `faulthandler_timeout=20` confirmed the
  wait is PostgreSQL DDL lock/transaction setup, not an application external-service
  call. A bounded run therefore stops before collecting assertions. Migration
  `k4a5b6c7d890` was separately applied successfully to both `carelink_test` and
  `carelink_dev`; live dev inspection currently reports no pending indexing jobs.
  Worker processing and Qdrant synchronization remain unverified because no jobs
  exist and the regression fixture cannot complete.
- Day 09 Batch 2: doctor appointment details now include a duplicate-safe Generate
  AI pre-visit summary control using the real appointment ID, with loading, error
  and doctor-review-required states. Frontend check, lint and 34 tests passed;
  authenticated live Groq generation and authorization verification remain pending.
- Day 09 pre-visit fix: invalid output was caused by using streamed free-form text
  and direct `json.loads`. Groq JSON mode, a typed Pydantic summary schema, fenced
  JSON handling and one bounded retry are now used. Focused RAG tests: 3 passed;
  Ruff and diff checks pass. Live appointment `77e7d75d-b4de-42ce-a9eb-f3ca68a5c6ca`
  invocation still requires an authenticated synthetic doctor session.
- Follow-up response-shape hardening: Groq structured content may be a JSON object/
  array rather than a string, and valid models may return simple string list items.
  The client now serializes structured content, bounds output with `max_tokens`, and
  the Pydantic schema accepts typed-but-simple section values while preserving all
  required keys/defaults. Pre-visit shape regression tests: 2 passed; Ruff clean.
- Pre-visit now avoids provider JSON entirely: factual sections are constructed from
  authorized PostgreSQL records, Qdrant contributes cited context, and Groq is used
  only for optional plain-text narrative. Provider failure returns factual data with
  `ai_summary_status=unavailable`, never fabricated clinical output.
- Pre-visit record mapping review found consultation indexing used the appointment ID
  instead of the newly created consultation ID. This was corrected so Qdrant context
  and pre-visit retrieval can resolve the same consultation records exposed by the
  doctor patient-record API. Authorization remains appointment-scoped.
- Day 10 Batch 3: added appointment-linked SOAP reports and signed addenda with
  verified-doctor/completed-appointment authorization, draft editing, signing,
  patient-only signed retrieval and immutable signed reports. Migration
  `l5b6c7d8e901` applied to `carelink_test` and `carelink_dev`; Ruff passes.
  Focused SOAP API tests remain to be added before full acceptance is claimed.
- Day 10 Batch 4: added doctor-authorized `POST /api/v1/appointments/{id}/soap/generate-draft`.
  It builds SOAP fields and source references from PostgreSQL, optionally adds a
  plain-text Groq narrative, saves only unsigned drafts, and refuses existing reports.
  Provider failure returns an unavailable narrative status without fabricated fields.
  Ruff and diff checks pass; focused SOAP API regression coverage remains pending.
- Day 10 Batch 5: added typed SOAP frontend controls for completed appointments,
  including AI draft generation, editable sections, draft saving and signing
  confirmation. Frontend check/lint passed with 34 tests; patient signed-report UI
  remains pending.
- Day 10 final acceptance: focused SOAP model/input tests ran 2 passed; Ruff and
  `git diff --check` passed. Frontend production build passed. Full database-backed
  SOAP lifecycle and live Groq acceptance were not executed in this run and are not
  claimed as passing.
- Day 10 Batch 5 completion: signed SOAP reports are now listed in the patient
  records workspace with read-only SOAP sections and signing timestamps. Doctor
  appointment details retain draft editing/signing controls. Frontend check, lint
  and 34 tests passed; backend Ruff and diff checks passed.
- Doctor appointment reopening now fetches the existing SOAP report and selects
  Generate, View/Edit Draft, or View Signed Report/Add Addendum based on status.
  Signed SOAP sections and addenda are read-only for patients; addenda are returned
  with patient reports. Frontend checks remain 34 tests passed; Ruff is clean.
- Day 09/10 milestone close: browser testing verified live pre-visit generation,
  patient data retrieval, signed SOAP visibility and addendum delivery. Remaining
  acceptance items are full database-backed SOAP lifecycle/authorization tests, live
  Groq SOAP narrative verification, newly generated-report field mapping, signed
  immutability API tests and Day 13 UI/performance improvements.
- Signed SOAP reports now include read-only addenda content and timestamps in patient
  retrieval responses. Backend Ruff and frontend checks remain clean.
- Day 11 Batch 1: added patient self-service and appointment-linked verified-doctor
  comprehensive report APIs. Reports combine active PostgreSQL history, processed
  documents, consultations and signed SOAP/addenda, with Qdrant citations and an
  optional plain-text Groq narrative. Unsigned SOAP drafts are excluded and provider
  failure returns factual data with an unavailable status. Focused response test and
  Ruff checks pass.
- Day 11 Batch 2: added authenticated comprehensive-report PDF endpoints and a
  patient report page. Added completed-appointment doctor reviews with 1–5 ratings,
  duplicate prevention, patient authorization and aggregate public rating data.
  Migration `m6c7d8e9f012` applied to test and development databases. Focused report
  tests: 2 passed; backend Ruff passed; frontend check/lint passed, while the test
  command did not complete in the bounded run.
- Day 12 admin completion: added admin audit listing and authorized patient/source
  reindex queueing. Focused admin route test passes; Ruff and diff checks pass.
- Day 11 frontend completion: patient appointments now provide completed-visit
  rating/review submission (1–5 stars and optional feedback). Patient comprehensive
  report viewing and PDF download are available. Frontend check/lint/tests passed
  (34); `DAY_11_REPORT.md` records actual scope and remaining doctor report UI work.
- Day 12 Batch 1: added admin dashboard statistics, sanitized user search/pagination,
  activation controls, indexing status/retry and PostgreSQL/system health endpoints.
  All routes require admin authorization and do not expose password fields. Focused
  route-registration test added; Ruff and diff checks pass.
- Day 12 admin frontend: dashboard now loads live statistics, users, indexing state
  and system health through shared authentication, with failed-job retry and error
  handling. Frontend check/lint/tests/build all passed (34 tests).
- Day 13 frontend foundation: centralized BaseLayout interaction layer now provides
  reduced-motion-aware reveal observers and pointer-responsive tilt for cards/panels,
  reusing existing Three.js medical scenes and premium styles without framework changes.
  Frontend check, lint, 34 tests and production build passed. Build retains the known
  large Three.js chunk warning; broader page-by-page redesign remains pending.
- Day 13 anatomy viewer: added the lazy-loaded interactive `HumanAnatomyViewer`
  using the CC BY-SA 4.0 Muscle Atlas/Z-Anatomy-derived `apps/web/public/models/body.glb`
  (6,494,440 bytes) with attribution in `ATTRIBUTION.md`. It provides OrbitControls
  rotation/zoom/touch damping, reset, idle rotation, raycast mesh highlighting,
  medical lighting, floor grid, reduced-motion and offscreen pausing, cleanup and
  an illustrative-anatomy disclosure. Patient dashboard now uses the viewer while
  retaining existing authenticated data cards. Frontend check, lint, 34 tests and
  production build pass; build retains the existing Three.js chunk-size warning.
- Day 13 patient dashboard rebuild: replaced the legacy patient welcome/sidebar/card
  layout with a compact near-black horizontal-navigation dashboard and responsive
  three-column schedule, anatomy and health-snapshot workspace. Existing authenticated
  appointment/history/consultation APIs populate the dashboard; no patient data is
  hardcoded. The anatomy GLB now mounts into its dedicated canvas host for correct
  sizing and loading behavior. Frontend checks/tests/build remain passing.
- Day 13 auth regression fix: the rebuilt patient dashboard now explicitly awaits
  `initializeProtectedSession()` before starting appointment/history/consultation
  requests, preventing protected calls from racing session restoration during route
  navigation or hard refresh. Existing shared refresh, JWT, RBAC and redirect rules
  remain unchanged. Astro checks, ESLint and diff checks pass; authenticated browser
  navigation still requires a valid synthetic browser session for final QA.
- Day 13 unified shell pass: protected pages now share a compact horizontal
  navigation shell through `WorkspaceLayout` instead of the legacy sidebar, with
  responsive mobile wrapping, charcoal surfaces and electric-blue active states.
  Existing page-specific API workflows remain unchanged; patient dashboard keeps
  the dedicated three-column anatomy workspace.
- Day 13 page modules: added page-specific appointment/discovery cards, filter
  grids, record surfaces, document panels, chat bubbles/composer layout and
  responsive report/admin table treatment in the shared premium stylesheet. API
  scripts remain unchanged and continue to render real data. Frontend check,
  lint and 34 tests pass; production build completed in 8.82 seconds. The known
  583 kB Three.js chunk warning remains the primary optimization blocker.
- Day 13 component rebuild: replaced patient appointments, doctor discovery,
  documents and AI chat page markup with dedicated headings, tabs, calendar/upload
  modules, responsive card grids, chat sidebar/composer and status surfaces. Existing
  TypeScript API renderers continue to target their original IDs and preserve real
  data, reviews, cancellation, uploads, streaming and citations. Check, lint, 34
  tests and production build pass.
- Day 13 remaining page components: added structured patient records/report
  headings, health summary metrics and fact-level comprehensive report rendering;
  introduced a live-data doctor dashboard with appointment metrics/actions; added
  upload/document, report and admin status-card styling without changing API
  handlers. Frontend check, lint, 34 tests and production build pass.
- Day 13 refresh diagnostics: categorized backend refresh failures as missing/unknown,
  replayed/revoked, expired or inactive-user without logging tokens; cross-tab token
  handoff timeout increased to 500 ms to avoid rotating the same cookie concurrently.
  Focused frontend checks/tests pass (34). Backend integration execution remains
  blocked by Neon DNS resolution in this environment.

- Day 13 security/deployment readiness: added `DAY_13_REPORT.md` and
  `DEPLOYMENT_CHECKLIST.md`. Confirmed existing auth/RBAC/CSRF, signed SOAP
  immutability, upload authorization, Markdown sanitization, secret ignore rules
  and anatomy attribution. npm audit was blocked by registry DNS; live Neon/Qdrant
  checks remain environment-dependent. Public-demo blockers are documented.
- Day 13 final AI UX pass: replaced the hand-rolled Markdown formatter with
  `marked` GFM parsing plus DOMPurify sanitization, added readable expandable
  citations, copy controls, unavailable historical-placeholder handling,
  aligned user/assistant bubbles and conversation-state hiding for welcome UI.
  Frontend checks, lint, 34 tests and build pass. Browser timing measurement was
  blocked because the local dev server was not running; no performance number is
  claimed. The Three.js chunk warning remains open.
- Day 13 performance verification: confirmed FastEmbed model reuse is already
  protected by an LRU cache and anatomy loading is intersection-lazy/offscreen
  paused; ordinary pages do not include the anatomy component. Local web and API
  health probes both timed out, so cold/warm navigation, auth restoration, API,
  Groq TTFT and GLB timings could not be measured honestly. No invented timing or
  unsafe cache was added.
Session close (Day 11–13): comprehensive reports/PDF routes, admin management UI,
doctor workspace and page components are locally implemented. Frontend check reported
0 errors, 34 tests passed and production build passed. Authenticated browser PDF
verification, live backend security/performance tests and Neon/Qdrant checks remain
pending. The existing admin `usersPage` lint error and credential rotation remain
documented blockers.
Final session verification (15 Dec 2026): frontend tests 34/34 passed, production
build passed, and Astro check completed with 0 errors. ESLint still fails on the
known unused `usersPage` binding in `admin/dashboard.astro`. Backend pytest stopped
during fixture setup because the configured Neon test host could not resolve; no
backend pass count is claimed. Authenticated PDF/browser workflow verification,
performance measurements, live Neon/Qdrant checks and credential rotation remain
release blockers.
Report PDF correction (final session): replaced hand-built fixed-line PDF output with
ReportLab Platypus A4 generation, wrapped tables, page footers and Unicode font
fallbacks. Internal UUIDs are excluded and nested clinical values are formatted.
The endpoint still uses existing authenticated patient/doctor authorization. Report
PDF browser visual inspection and long-report live verification remain blocked by
database/browser connectivity; local PDF generation and Ruff pass.
Comprehensive report frontend/PDF follow-up: duplicate inner headings were removed
from patient and doctor report routes; authenticated PDF controls remain intact.
ReportLab is now a production dependency in `apps/api/pyproject.toml`, with local
Unicode synthetic PDF generation verified (`%PDF-1.4`, 42 KB). Astro check passed
with 0 errors, frontend tests remain 34/34, and production build passed. ESLint's
existing `usersPage` unused binding remains unresolved; live browser PDF inspection,
database-backed workflow verification and performance measurements remain blocked.
Patient-record regression fixes: new document/history/consultation records now flush
before durable indexing jobs are enqueued, preventing null source IDs and transaction
503s. The stale patient-record migration assertion now derives the current Alembic
head dynamically. Admin dashboard pagination fetch no longer binds an unused result;
frontend ESLint now passes. Ruff passes for affected backend files. Targeted database
tests still cannot execute because the configured Neon hostname remains unresolved in
this execution environment.
Day 14 deployment preparation: added Render service configuration, Vercel rewrite
template, production-safe environment examples, and ReportLab production dependency.
Frontend check, lint and 34 tests pass; backend Ruff passes. Render persistent disks
are not a free-tier guarantee, so private document persistence remains a deployment
choice requiring free object storage or an approved paid disk. Live deployment,
Neon/Qdrant smoke tests, production cookie/CORS verification and dependency audit
remain pending.
Day 14 storage/deployment preparation: added a server-only storage abstraction with
local filesystem development storage and Supabase private Storage REST support for
production uploads, downloads and deletion. Render no longer requires a persistent
disk; production uses `STORAGE_BACKEND=supabase` and private bucket credentials.
Affected backend Ruff and diff checks pass. Supabase live integration, vulnerability
audits and Render/Vercel smoke tests remain pending because external connectivity and
deployment credentials are not available here.

Chat voice patch verification: applied the appointment-scoped private media and
bounded audio-call signaling patch. Added direct-message media columns and transient
call state in migration `q0a1b2c3d456`; development is upgraded to that Alembic head
and `alembic check` reports no drift. Media allowlisting/size validation, signaling
state transitions, attachment scoping, contact authorization and idempotent message
retry tests pass (7 focused tests). Ruff, Astro check, ESLint, 34 frontend tests and
the production build pass. Attachment downloads now use an appended download anchor
and revoke its object URL after completion. The full backend suite could not complete
because the configured Neon test hostname intermittently failed DNS resolution (162
passed before 3 DNS failures and 122 setup errors); no aggregate pass claim is made.
Live authenticated desktop/mobile messaging, microphone/WebRTC calls, production
migration and Vercel smoke verification remain deployment-environment checks.

Release verification for chat voice (16 Dec 2026): commit `6a44ad4` was pushed to
`origin/main`; both existing Vercel production deployments reached Ready. The
backend health endpoint and frontend home/login routes returned HTTP 200. No
production database migration was executed because the local configuration points
to `carelink_dev` and no verified production database target was exposed to this
workspace; run the migration only from the production-controlled environment.

RTC/video signaling slice: added authenticated audio/video call selection in the
messaging header, local/remote video elements, camera permission handling, video
media-track validation, and explicit audio/video media type preservation through
offer/answer signaling. Existing TURN credential retrieval, ICE candidate checks,
timeouts, mute and audio-output controls remain intact. Focused backend coverage is
8 passing tests; Astro check, ESLint, 34 frontend tests and production build pass.
TURN remains optional and unconfigured locally, so restrictive-network relay testing
requires a configured free/self-hosted relay and two authenticated browser sessions.

Communication continuation: added migration `s2c3d4e5f678` with message reaction,
reply/edit/delete metadata, presence, notification-event and per-user conversation
preference storage. Added authorized APIs for message search, reactions, editing,
soft deletion, presence heartbeats, notification listing/read state and pin/mute/
archive preferences. Development Alembic check is clean and focused communication
tests remain 8 passing. The production database is still at `q0a1b2c3d456` because
Vercel's hidden `DATABASE_URL` cannot be safely retrieved in this workspace.
