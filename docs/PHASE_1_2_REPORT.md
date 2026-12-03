# Phase 1.2 completion report

Date: 2026-12-03. Environment: native Windows, root .venv, Python 3.12.10.

## Files created

- apps/api/pyproject.toml: packaging, runtime/dev requirements, pytest and Ruff settings.
- apps/api/requirements-dev.lock: exact resolved dependency snapshot (Windows/Python 3.12).
- apps/api/app/__init__.py: package marker.
- apps/api/app/core/__init__.py: configuration package marker.
- apps/api/app/core/config.py: root dotenv, environment overrides, validated CORS/synthetic mode.
- apps/api/app/main.py: injectable application factory, middleware, API/docs registration.
- apps/api/app/routers/__init__.py: router package marker.
- apps/api/app/routers/health.py: GET /api/v1/health liveness route.
- apps/api/app/schemas/__init__.py: schema package marker.
- apps/api/app/schemas/health.py: typed response contract.
- apps/api/tests/conftest.py: isolated settings and TestClient fixture.
- apps/api/tests/test_health.py: health, method rejection, Swagger and OpenAPI checks.
- apps/api/tests/test_config.py: settings precedence/validation and CORS checks.
- docs/adr/0004-backend-initialization.md: authorized scope and architecture decision.
- docs/PHASE_1_2_REPORT.md: this report.

Updated: AGENTS.md, CLAUDE.md, README.md, .env.example, docs/PROGRESS.md,
docs/adr/README.md. Existing placeholder files and confidential sources preserved.
Generated site-packages, editable-install metadata and caches remain Git-ignored.

## Commands executed

All commands ran from D:\carelink using PowerShell. Inspection used Get-Content
for the requested guidance, README, .env.example, ADR 0001 and the full local
page-by-page brief/plan reference; Get-ChildItem inspected apps/api. Git status
and pip list established the initial state (only pip installed in the environment).
Python/patch operations wrote the files listed above and updated documentation.
Official FastAPI CORS and Pydantic Settings documentation was consulted.

```powershell
git status --short
.\.venv\Scripts\python.exe -m pip list
.\.venv\Scripts\python.exe -m pip install -e './apps/api[dev]'
.\.venv\Scripts\python.exe -m pytest apps/api/tests
.\.venv\Scripts\python.exe -m ruff check apps/api
.\.venv\Scripts\python.exe -m ruff format --check apps/api
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --app-dir apps/api --host 127.0.0.1 --port 8000
Invoke-WebRequest http://127.0.0.1:8000/api/v1/health -TimeoutSec 5
Invoke-WebRequest http://127.0.0.1:8000/docs -TimeoutSec 5
Invoke-WebRequest http://127.0.0.1:8000/openapi.json -TimeoutSec 5
Invoke-WebRequest http://127.0.0.1:8000/api/v1/health -Method Options -Headers @{Origin='http://localhost:4321';'Access-Control-Request-Method'='GET'} -TimeoutSec 5
.\.venv\Scripts\python.exe -m pip freeze --exclude-editable | Set-Content -Encoding utf8 apps/api/requirements-dev.lock
git diff --check
```

The pip install command was retried with network permission after sandbox DNS
failure fetching setuptools. The first inline Python HTTP probe timed out inside
the sandbox before starting Uvicorn. The successful verification used Start-Process
with -WindowStyle Hidden, the Uvicorn arguments above, a two-second startup wait,
HTTP assertions, and Stop-Process in finally to stop only its own server process.
No persistent server was left running. No global Python installation was modified.

## Test results

11 tests passed in 0.19 seconds. One upstream StarletteDeprecationWarning says its
httpx TestClient integration is deprecated in favor of httpx2. The user-requested
httpx remains installed; no warnings were suppressed and no tests failed.

## Lint and dependency results

Ruff: all checks passed. Format check: 11 files already formatted.
pip check: no broken requirements found. Exact versions are in requirements-dev.lock.

## Local HTTP verification

Health: HTTP 200, {"status":"ok"}. Swagger HTML and OpenAPI JSON: HTTP 200.
Allowed-origin CORS preflight: HTTP 200 with the expected origin header.
Swagger HTML was checked; its CDN-powered UI was not interactively browser-tested.

## Blockers and milestone boundary

No remaining blocker. Initial sandbox network restrictions were resolved using
approved execution. No authentication, database, booking, RAG or AI implemented.
No Docker/WSL, paid resources, commits or pushes. Phase 1.2 is complete; stop here.
