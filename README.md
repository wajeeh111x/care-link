# CareLink

AI-assisted doctor and patient platform, currently at Phase 1.3 frontend initialization.
The FastAPI backend provides configuration, development CORS, health and API docs.
The Astro-only frontend includes a responsive landing page and health indicator. This is not a clinical product.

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
already exist. APP_ENV, DATA_MODE and CORS_ORIGINS are consumed by the backend;
other settings remain reserved for future work.

## Repository layout

```text
carelink/
  AGENTS.md                 Canonical requirements and development rules
  CLAUDE.md                 Claude entry point to the same rules
  .env.example              Safe future configuration placeholders
  .gitignore                Confidentiality and generated-file exclusions
  apps/
    web/
      src/pages/            Future Astro SSR routes
      src/islands/          Unused legacy placeholder (no React)
      src/components/       Reusable native Astro components
      src/lib/              Future API client and frontend helpers
      public/               Future public static assets; never private uploads
      tests/                Future frontend tests
    api/
      app/main.py           FastAPI application factory
      app/core/config.py    Pydantic Settings
      app/routers/          Health endpoint
      app/services/         Future business services
      app/models/           Future persistence models
      app/schemas/          Typed health response
      tests/                Health, docs, configuration and CORS tests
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
rebuildable, and uploaded files private. These services are not configured yet.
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
initialization, databases, Docker and CI remain pending. Backend initialization is
completed separately as Phase 1.2.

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
configuration changes. CORS permits GET and no credentialed requests in this milestone.
CORS is browser policy, not authorization. No production deployment is configured.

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
in the root environment. No business tables or migration revisions exist yet.

Local prerequisite: install PostgreSQL **16** for Windows from
https://www.postgresql.org/download/windows/ (EDB installer). Select the server and
command-line tools; pgAdmin is optional. No Docker, WSL, StackBuilder add-ons or paid
service is needed. Installation/service setup may require Windows administrator
access. Start the PostgreSQL service and confirm its port (default 5432).

Create dedicated non-superuser login roles and two empty databases: `carelink` and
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
distinct from DATABASE_URL. They check PostgreSQL 16, SELECT 1 and temporary-table
rollback/session release. They skip only when not configured; configured connection
failures fail the tests. No real patient data or persistent business tables are used.
Current machine lacks detected PostgreSQL installation/configuration; live checks
are pending. Astro's six known advisories remain an unresolved deployment blocker.

## Active 14-day MVP sprint

**December 4-17, 2026**, target deployment **December 17** (Asia/Karachi).
Continue from Phase 1.4; do not rebuild the project. See [daily sprint plan](docs/14_DAY_SPRINT.md)
for tasks, dependencies, deliverables, acceptance gates and original-brief coverage.
Render hosts FastAPI; Vercel hosts the Astro-only frontend. PostgreSQL and Qdrant
will be managed services, subject to verified free-tier eligibility and limits.
No resources were created by this planning update.

Open blockers: database connectivity/test DB; Astro security advisories and version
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
