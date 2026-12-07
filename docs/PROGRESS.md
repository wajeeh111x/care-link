# CareLink progress

## Phase 3.7 — Final Day 03 verification (2026-12-08)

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

Last updated: 2026-12-04 (Asia/Karachi).

## Current status

Phase 2.1 user/profile models and migrations are complete and live-verified on
Neon PostgreSQL 18 development/test databases. Phase 2.2 patient/doctor registration
and Argon2id password security are complete: 70 backend and 5 frontend tests pass.
No login, JWT or frontend authentication is implemented. PostgreSQL and Qdrant
foundations are preserved. Historical entries below describe earlier checkpoints;
this current status and latest Day 02 entry supersede stale blockers/counts.
The broader runnable-stack/release gate remains open: CI, hosting eligibility,
Astro advisories, private storage/ingestion and access-policy decisions are outstanding.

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
