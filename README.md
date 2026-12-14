# CareLink

## Day 04 status (2026-12-09)

Phases 4.1-4.7 add PostgreSQL appointment and availability models, APIs, concurrency
protection, lifecycle audit history, and Astro booking/calendar workflows. Details
and release gates are in [DAY_04_REPORT.md](docs/DAY_04_REPORT.md). User-reported
manual regression: 41 authentication tests and 34 appointment integration tests
passed; the full backend regression was reported passing, but an aggregate total is
not available in the recorded results. Frontend: **26 tests passed**. Migration
`e7a8b9c0d123` is recorded as the Alembic head on development and test databases,
with drift checks passing.

Live authenticated browser acceptance, production cookie behavior, current test DB
connectivity, and credential rotation remain unconfirmed. This is a synthetic-data
development preview, not a clinically validated healthcare product.

CareLink is an AI-assisted doctor and patient portfolio/demo platform. It is not for
commercial delivery or real patient data. The Astro-only frontend uses native Astro
components, TypeScript, Tailwind and Three.js; the FastAPI backend uses SQLAlchemy,
Alembic and PostgreSQL. Patient history, private document APIs, extraction and a
timeline are implemented. Qdrant is configured for retrieval work; SOAP reports and
AI/RAG features remain pending. See [progress](docs/PROGRESS.md) for verified scope.

## Development environment

Use Windows, VS Code, Python 3.12.10 and Node.js 24. The existing root `.venv`
is preserved. Development is native Windows initially; Docker comes later.
All patient data must be synthetic. Budget is zero; no paid services or GitHub push.

From the repository root in PowerShell:

```powershell
.\.venv\Scripts\python.exe --version
node --version
git status --short
```

Optional activation: `.\.venv\Scripts\Activate.ps1`. If local execution policy
prevents activation, use the Python executable directly; no policy change is required.
When configuration is needed, copy `.env.example` to `.env` only if `.env` does not
already exists. APP_ENV, DATA_MODE, CORS_ORIGINS, database URLs, JWT configuration
and Qdrant settings are consumed by the backend. Keep values in ignored local
environment files and use placeholders only in `.env.example`.

## Repository layout

```text
carelink/
  AGENTS.md                 Canonical requirements and development rules
  CLAUDE.md                 Claude entry point to the same rules
  .env.example              Safe future configuration placeholders
  .gitignore                Confidentiality and generated-file exclusions
  apps/
    web/
      src/pages/            Landing, auth, workspace, appointment and patient-record routes
      src/components/       Reusable native Astro components
      src/lib/              Auth, doctor, availability, appointment and records clients
      public/               Future public static assets; never private uploads
      tests/                Future frontend tests
    api/
      app/main.py           FastAPI application factory
      app/core/config.py    Pydantic Settings
      app/routers/          Auth, doctor, admin, appointment, records and health APIs
      app/services/         Auth, token, vector-store and private-storage services
      app/models/           User, profile, appointment, history and document models
      app/schemas/          Typed API request/response schemas
      tests/                Unit and database-backed integration tests
      pyproject.toml        Dependencies, packaging, pytest and Ruff configuration
  tests/e2e/                Future cross-application journey tests
  scripts/                  Future Windows-friendly development utilities
  infra/                    Reserved for later Docker/infrastructure work
  docs/
    PROGRESS.md             Eight phases, status, gates and blockers
    adr/                    Decisions and reusable ADR template
    private/                Ignored complete source text and source hashes
    *.pdf                   Ignored confidential source documents
  .venv/                    Existing ignored Python environment
```

Empty directories use `.gitkeep`; these files contain no implementation.
Frontend and backend remain separate deployable applications in one repository.
Shared packages will be introduced only when real shared code exists.

## Architecture intentions

Astro 5 SSR + native Astro components + TypeScript + Tailwind for the web; FastAPI + Pydantic,
SQLAlchemy and Alembic for the API. PostgreSQL will be authoritative, Qdrant
rebuildable, and uploaded files private. Neon PostgreSQL 18 and Qdrant Cloud are configured; private file storage remains pending.
The MVP AI layer will use Groq API free tier only. The model remains configurable.
Groq account eligibility, quotas and model capabilities still require verification. AI supports authorized doctors, never
advises patients directly, and requires citations and doctor review.

## Working references

Read `AGENTS.md`, `CLAUDE.md`, `docs/PROGRESS.md` and `docs/adr/` before development.
Both supplied PDFs are stored locally under `docs/` and excluded from Git.
`docs/private/SOURCE_REFERENCE.md` preserves their complete extracted text by page
with SHA-256 hashes. Original PDFs remain authoritative for tables and diagrams.
These private references are intentionally absent from any future clone.

The original PDF roadmap is historical; the active target is December 17, 2026. This requested setup is complete;
the source plan's broader Phase 1 runnable-stack/CI gate remains pending. Frontend
and database initialization are complete. Docker remains deferred and CI is pending.

## Git and privacy

Keep confidential documents in `docs/private/` or `docs/confidential/`; PDFs directly
under `docs/` are also ignored. Never force-add them. Keep real data out of the project.
`.env.example` may be tracked only with safe placeholders. `.env`, environments,
credentials, private keys, uploads, local stores, caches and preview files are ignored.
Lockfiles are intentionally not ignored.

```powershell
git check-ignore -v docs/CareLink_Intern_Project_Brief.pdf docs/CareLink_Project_Phasing_Plan.pdf .venv/pyvenv.cfg .env
git ls-files
git diff --check
```

Review staged content before any future commit. Ignore rules do not remove files
already tracked by Git or prevent an intentional force-add. No remote action is
part of this setup.

## Backend commands (PowerShell, repository root)

```powershell
.\.venv\Scripts\python.exe -m pip install -e './apps/api[dev]'
.\.venv\Scripts\python.exe -m pytest apps/api/tests
.\.venv\Scripts\python.exe -m ruff check apps/api
.\.venv\Scripts\python.exe -m ruff format --check apps/api
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --app-dir apps/api --host 127.0.0.1 --port 8000 --reload
```

In another PowerShell terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

Expected HTTP 200 JSON: `{"status":"ok"}`. Stop with Ctrl+C.
Swagger: http://127.0.0.1:8000/docs; OpenAPI: http://127.0.0.1:8000/openapi.json.
Swagger's browser UI loads assets from a public CDN; the OpenAPI JSON works offline.
Health is a liveness check, not a database or external-service readiness check.

Settings read the repository-root `.env` regardless of working directory; process
variables override dotenv values. No `.env` is required for default development.
APP_ENV accepts development/test/production; DATA_MODE accepts only synthetic.
CORS_ORIGINS must be a JSON list of explicit HTTP(S) origins, without paths or
trailing slashes. Use `[]` to disable browser cross-origin access. Restart after
configuration changes. CORS permits GET, POST, PATCH and DELETE for explicitly
trusted origins with credentials enabled. CORS is browser policy, not authorization.
No production deployment is configured.

Day 13 security and deployment readiness evidence is maintained in
`docs/DAY_13_REPORT.md` and `docs/DEPLOYMENT_CHECKLIST.md`. Public-demo release
still requires credential rotation, durable private document storage, deployed
HTTPS cookie verification, live service smoke tests and dependency audit results.

Example PowerShell override:

```powershell
$env:CORS_ORIGINS = '["http://localhost:4321"]'
```

Dependencies and developer tools install only into the existing root environment.
`apps/api/requirements-dev.lock` records the resolved Windows/Python 3.12 versions.
To reproduce them, add `-c apps/api/requirements-dev.lock` to the install command.
Regenerate intentionally with `python -m pip freeze --exclude-editable` from this
environment after dependency updates.
See `docs/PHASE_1_2_REPORT.md` for the file inventory, commands and verification.

## Phase 1.3 frontend

Astro 5 only: native components, strict TypeScript, Tailwind and vanilla scripts.
No React/shadcn/ui; this replaces the earlier architecture intentions above.

From the repository root:

```powershell
npm --prefix apps/web ci
npm --prefix apps/web run dev
npm --prefix apps/web run check
npm --prefix apps/web run lint
npm --prefix apps/web test
npm --prefix apps/web run build
```

Open http://127.0.0.1:4321 with the backend running on port 8000. The landing
page shows loading, connected or disconnected state, with a retry button.
Copy apps/web/.env.example to apps/web/.env for a different PUBLIC_API_BASE_URL.
Astro reads its own app-local environment, not the backend root .env. Public values
are embedded at build time: rebuild after changing them and never put secrets there.
Backend CORS_ORIGINS must include the exact browser origin.

Production preview: from apps/web, set `$env:HOST='127.0.0.1'` and
`$env:PORT='4321'`, then `npm start`. Stop servers with Ctrl+C.

## Phase 1.4 PostgreSQL infrastructure

PostgreSQL is the source of truth. SQLAlchemy 2, psycopg 3 and Alembic are installed
in the root environment. Phase 2.1 added users and profiles through revision 0001_users_profiles.

Current database: managed Neon PostgreSQL 18, with separate carelink_dev and
carelink_test databases already configured. No native PostgreSQL installation is
required. Keep connection strings only in ignored root .env.

Create dedicated non-superuser login roles and two empty databases: `carelink_dev` and
`carelink_test`, preferably with different owner roles. Set passwords interactively
with psql `\password`, never in shell history or committed scripts. Give each role
access only to its own database/schema. Store URL-encoded credentials in ignored
root `.env` as DATABASE_URL and TEST_DATABASE_URL (see .env.example). Do not send
passwords in chat. Use the psycopg scheme `postgresql+psycopg://`.

```powershell
& 'C:/Program Files/PostgreSQL/16/bin/pg_isready.exe' -h localhost -p 5432
.\.venv\Scripts\python.exe -m pip install -e './apps/api[dev]'
.\.venv\Scripts\python.exe -m alembic -c apps/api/alembic.ini current
.\.venv\Scripts\python.exe -m pytest apps/api/tests -m integration
.\.venv\Scripts\python.exe -m pytest apps/api/tests
```

`GET /api/v1/health` remains process liveness. `GET /api/v1/ready` executes SELECT 1
and returns 200 `{"status":"ready"}`, or generic 503 `{"detail":"Database unavailable"}`.
No credentials, exception details or connection strings are returned. Readiness is
not a schema/migration-version check. Missing configuration allows liveness but
fails readiness; malformed configured URLs fail startup.

One engine/pool lives for each app lifespan, disposed at shutdown. Each request gets
its own session; exceptions roll back and the context closes/releases the connection.
There is no implicit commit; future services must explicitly commit transactions.
Connect, pool-wait and statement timeouts are five seconds. No tables are created
at startup. Alembic uses the same settings directly (no credentials in alembic.ini).
Future revisions: use `alembic -c apps/api/alembic.ini revision --autogenerate -m NAME`
and review before `upgrade head`; neither is needed in this milestone.

Integration tests require TEST_DATABASE_URL ending in a database name `_test`,
distinct from DATABASE_URL. They check PostgreSQL 16/18 compatibility, SELECT 1 and temporary-table
rollback/session release. They skip only when not configured; configured connection
failures fail the tests. No real patient data or persistent business tables are used.
Managed Neon live checks now pass; the previous native-install blocker is obsolete. Astro's six known advisories remain an unresolved deployment blocker.

## Active 14-day MVP sprint

**December 4-17, 2026**, target deployment **December 17** (Asia/Karachi).
Continue from Phase 1.4; do not rebuild the project. See [daily sprint plan](docs/14_DAY_SPRINT.md)
for tasks, dependencies, deliverables, acceptance gates and original-brief coverage.
Render hosts FastAPI; Vercel hosts the Astro-only frontend. PostgreSQL and Qdrant
will be managed services, subject to verified free-tier eligibility and limits.
No resources were created by this planning update.

Open blockers: Astro security advisories and version
approval; Vercel Hobby eligibility; Render quotas/sleep and free PostgreSQL expiry;
private durable storage; Qdrant/LLM access; deployment source permissions; clinical
access/retention and evaluation requirements. All remain tracked in the sprint plan.
A Node standalone build is not yet a verified Vercel deployment: adapter validation
is scheduled early. The deadline never overrides authorization, citations, doctor
sign-off or privacy. If gates remain open, deployment is delayed rather than unsafe.

## Groq-only MVP LLM decision

Groq free tier is the sole MVP LLM provider. `.env.example` now documents LLM_MODEL,
GROQ_API_KEY and bounded timeout/retry settings; these are **future configuration**,
not currently consumed by the backend. No Groq calls or AI features were added.
Implement the provider-independent generation interface only in the RAG/AI phase.
Chat streams; JSON reports use supported model capabilities plus Pydantic validation.
Rate limits/timeouts fail safely, with bounded retries and no paid/provider fallback.
No Ollama/Claude integration is scheduled. Keep keys backend-only and synthetic data
only. Full design and acceptance criteria: docs/adr/0006-groq-only-mvp.md.

## Day 02 / Phase 2.1 (December 4, 2026)

Existing foundations were reviewed from commit 6cb91bd. No frontend/authentication
features are added. Models: User, PatientProfile, DoctorProfile in app/models/users.py;
ADR 0007 records constraints, nullability and deferred discovery tables.
No password hashes are exposed in repr or API responses; there are no user endpoints.
The next milestone must hash passwords and explicitly allowlist response fields.

```powershell
.\.venv\Scripts\python.exe -m pytest apps/api/tests --tb=short
.\.venv\Scripts\python.exe -m ruff check apps/api
.\.venv\Scripts\python.exe -m ruff format --check apps/api
```

Migration tests require carelink_test and create unique schemas rolled back on exit;
existing public data is preserved. After all migration/model tests pass, the guarded
`scripts/apply_phase_2_1.py` command upgrades test first, then development, requires
TLS and expected database names, and refuses unknown revisions/unversioned tables.
It prints no provider errors or URLs. Do not downgrade development as a test.
No GitHub push is performed. See docs/PHASE_2_1_REPORT.md for actual results.

## Phase 2.2 registration (December 4, 2026)

`POST /api/v1/auth/register` accepts JSON with `email`, `password`, `role` and
`profile`. Role must be `patient` or `doctor`. Both require `profile.full_name`;
doctors also require `profile.license_no`. Additional validated demographic fields
are described by Swagger/OpenAPI. Unknown fields are rejected, including admin,
verification status, active flag, ratings, user ID and password hash overrides.

Passwords are 15-128 characters, with Unicode/spaces preserved (no trimming or
composition rules); blank-only, NUL and invalid Unicode values are rejected.
Passwords are wrapped in SecretStr and stored only as salted Argon2id hashes using
argon2-cffi's RFC 9106 low-memory profile: 64 MiB, 3 iterations, parallelism 4.
Email syntax is validated without DNS/mail delivery; emails are trimmed, normalized
and lowercased. This does not prove ownership of an email address.

Successful registration returns 201 with id, email, role, is_active, created_at and
verification_status (pending for doctors, null for patients). It creates no session
or token. Both user/profile commit together. PostgreSQL uniqueness handles concurrent
registration: duplicate email returns 409; invalid input returns a sanitized 422;
unavailable database/persistence returns a generic 503. No raw validation input,
password, hash or database error is returned. CORS is not an authorization mechanism.

Use Swagger locally with synthetic accounts only. Do not place real passwords in
shell commands/history or enable request-body/SQL parameter logging. No frontend
authentication pages exist. No new environment secrets or database migrations are
needed for this milestone. Existing schema revision remains 0001_users_profiles.

Run the backend commands above. Registration integration tests use a unique,
committed schema in carelink_test to test genuine parallel transactions, then drop
only that generated schema in teardown. Public test data and development data are
untouched. An interrupted test run can leave a phase22_* schema; inspect ownership
before manual cleanup. Never run these tests against carelink_dev.

See docs/PHASE_2_2_REPORT.md and ADR 0008. Login/JWT, email ownership verification,
account recovery, abuse/rate-limit controls and admin provisioning remain future
work. Registration must not be publicly deployed until release security gates pass.

## Day 04 appointments (December 8-9, 2026)

## Day 05/06 medical records and documents (December 10-11, 2026)

Patient history APIs cover seven categories with ownership and archive semantics.
Private documents support PDF/PNG/JPEG validation, metadata, archive, download and
PDF extraction status. Doctors use appointment-based clinical access. Frontend
verification on December 11 passed check, lint, 33 tests and production build.
Live database verification and fixture creation remain blocked by Python/psycopg
DNS resolution for the configured Neon host; no credentials or connection strings
were changed or printed. See the Day 05 and Day 06 reports.

Medical history navigation links to the records workspace, including the read-only
consultation timeline with doctor names, dates and available clinical details.

The backend now provides doctor weekly availability and date exceptions, public
verified-doctor slot generation, patient booking, role-scoped appointment listing,
and doctor/patient lifecycle transitions. UTC instants are stored with the IANA
scheduling timezone; PostgreSQL exclusion constraints prevent active overlaps for
both doctors and patients. Lifecycle changes are recorded in an audit history.

Doctor routes include `/doctor/availability` and `/doctor/appointments`; patients
book from `/patient/doctors/[id]` and manage visits at `/patient/appointments`.
The doctor calendar offers month, week and day timelines. Appointment booking,
availability management, refresh coordination and diagnostic redaction are covered
in [DAY_04_REPORT.md](docs/DAY_04_REPORT.md).

Reported verification: 26 frontend tests, 41 authentication tests and 34 appointment
integration tests passed. The full backend regression was manually reported passing,
but no aggregate total is present in the recorded output. Migration head is
`e7a8b9c0d123`; test/development drift checks were reported clean. Live authenticated
browser acceptance and database connectivity must be rechecked before deployment.

Day 05–08 checkpoint: medical history, private documents, FastEmbed/BM25 embeddings,
Qdrant hybrid retrieval, Groq RAG chat, conversation persistence and the FastAPI
lifespan indexing worker are implemented. Focused worker tests (2) and RAG/Qdrant
tests (6) pass. The patient-record regression remains blocked during Neon isolated
schema Alembic setup by a PostgreSQL DDL lock; it is not claimed as passing.

Day 09–10 checkpoint: browser-verified pre-visit generation, patient record retrieval,
signed SOAP visibility and addendum delivery. Remaining acceptance includes full
database-backed SOAP lifecycle/authorization tests, live Groq SOAP narrative checks,
new-report SOAP field mapping verification, signed immutability API tests and Day 13
UI/performance work.
## Current checkpoint

Day 11–13 report, admin and workspace work is locally implemented. Frontend result:
34 tests passed, Astro check reported 0 errors, and production build passed.
Outstanding: authenticated PDF browser verification, the existing admin `usersPage`
lint error, live Neon/Qdrant tests and rotation of previously exposed development
credentials. No production deployment or GitHub push was performed.
