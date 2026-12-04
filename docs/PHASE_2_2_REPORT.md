# Phase 2.2 - User registration and password security

Date: December 4, 2026 (project Day 02, Asia/Karachi).

## Scope and review

Reviewed AGENTS.md, CLAUDE.md, README.md, PROGRESS.md, 14_DAY_SPRINT.md,
PHASE_2_1_REPORT.md, ADR 0007, current models, migrations, session handling,
application lifecycle, configuration and tests. Latest commit remains 6cb91bd.
Preserved existing uncommitted Phase 2.1 work and unrelated Untitled-1.ipynb.
The explicit Phase 2.2 request supersedes the earlier model-only scope.

## Changes

Created:

- apps/api/app/core/passwords.py: Argon2id hashing and safe verification.
- apps/api/app/schemas/registration.py: discriminated patient/doctor requests,
  bounded profile fields, SecretStr password and explicit public response.
- apps/api/app/services/registration.py: one user/profile transaction and
  PostgreSQL-backed duplicate-email handling, including concurrent requests.
- apps/api/app/routers/registration.py: POST /api/v1/auth/register, sanitized
  validation failures, duplicate 409 and generic persistence-unavailable 503.
- apps/api/tests/test_passwords.py: salt, parameters, verification/mismatch,
  malformed hash and Unicode/whitespace preservation tests.
- apps/api/tests/test_registration.py: request validation/privacy, forbidden
  privileges, CORS, unavailable configuration and live transaction/race tests.
- docs/adr/0008-registration-security.md: decisions and remaining security gates.
- docs/PHASE_2_2_REPORT.md: this report.

Updated:

- apps/api/app/main.py: registration router and trusted-origin GET/POST CORS.
- apps/api/pyproject.toml and requirements-dev.lock: argon2-cffi 25.1.0,
  email-validator 2.4.0 and transitive argon2-cffi-bindings 26.2.0, cffi 2.1.1,
  pycparser 3.12 and dnspython 2.9.2. Existing dependency versions constrained
  during installation; no unrelated upgrades or global installation.
- AGENTS.md and CLAUDE.md: authorized Phase 2.2 scope and registration rules.
- README.md: endpoint contract, validation, password policy, errors and test usage.
- docs/PROGRESS.md: current status, completion evidence and outstanding work.
- docs/14_DAY_SPRINT.md and docs/adr/README.md: milestone checkpoint and ADR index.

No schema/model/migration change was needed. Development data and environment
secrets were not changed. No login, JWT, frontend auth, admin provisioning, paid
resources, Git commits or pushes. Astro source and its lockfile are unchanged.

## Behavior and security

Patients require full name; doctors require full name and license number. Other
allowed profile fields follow ADR 0007 and have bounded validation. Unknown fields
are rejected at both levels, including status/is_active/id/hash/rating overrides.
Doctors are always pending. The response contains only id, email, role, is_active,
created_at and verification_status; no ORM serialization or password material.

EmailStr validates syntax without DNS/delivery, then the complete email is normalized
and lowercased. PostgreSQL's existing users_email_key constraint arbitrates races.
A duplicate transaction returns 409; it cannot leave an orphan profile/user.
Profile insertion failure rolls back the user insertion and permits a clean retry.

Password policy: 15-128 characters, preserved Unicode/spaces, no composition rules;
blank-only, NUL and invalid Unicode rejected. Explicit Argon2id RFC 9106 low-memory
profile: 64 MiB, time cost 3, parallelism 4 with random salts. Password input is never
logged. Validation failures return a fixed 422 message because even error messages,
locations and malformed JSON can contain raw password input. Database errors are
not logged or returned. Existing hide_parameters engine configuration is preserved.

## Test isolation

New integration tests assert carelink_test, distinct from development, and live TLS.
They migrate a unique phase22_UUID schema and commit it so parallel connections
can test real transaction conflicts. They drop only that schema in teardown.
Existing public test data and development data are untouched. Existing Phase 2.1
migration/constraint tests retain their own transactional schemas. No destructive
public-schema reset, development downgrade or real patient data is involved.

## Commands executed

Commands ran in PowerShell from D:\carelink using the existing root .venv:

```powershell
git status --short
git log -1 --oneline
git diff --stat
git diff --check
git check-ignore -v .env .venv/pyvenv.cfg docs/CareLink_Intern_Project_Brief.pdf docs/CareLink_Project_Phasing_Plan.pdf
.\.venv\Scripts\python.exe -m pip install -e './apps/api[dev]' -c apps/api/requirements-dev.lock
.\.venv\Scripts\python.exe -m pip freeze --exclude-editable | Set-Content -Encoding utf8 apps/api/requirements-dev.lock
.\.venv\Scripts\python.exe -m pytest apps/api/tests/test_passwords.py apps/api/tests/test_registration.py -m 'not integration' --tb=short
.\.venv\Scripts\python.exe -m pytest apps/api/tests --tb=no
.\.venv\Scripts\python.exe -m ruff check apps/api --fix
.\.venv\Scripts\python.exe -m ruff format apps/api
.\.venv\Scripts\python.exe -m ruff check apps/api
.\.venv\Scripts\python.exe -m ruff format --check apps/api
.\.venv\Scripts\python.exe -m pip check
npm --prefix apps/web test
npm --prefix apps/web run lint
npm --prefix apps/web run check
```

Also used Get-Content for repository review, apply_patch/Python for edits, and a
read-only TestClient script to check existing live health/database/vector readiness
and OpenAPI. No environment values, hashes or provider error details were printed.
Initial Ruff check identified three long lines; formatting corrected them and the
subsequent check passed. This was resolved before final verification.

## Verification

Focused non-integration run: 28 passed, 5 integration tests deselected (run in the
full suite separately). Frontend: 5 tests passed, ESLint passed, Astro check returned
zero errors/warnings/hints. Ruff lint and formatting passed (31 Python files).
pip check reported no broken requirements. Git exclusions and diff whitespace checks
passed. Live /api/v1/health, /api/v1/ready and /api/v1/vector/ready each returned 200.
OpenAPI includes registration and no login route. Full backend result recorded below.

## Blockers and next scope

No implementation blocker identified for this milestone. This is not a complete
authentication system or deployment authorization. Email ownership, login/token
lifecycle, recovery, admin provisioning and abuse/rate limits remain future work.
Duplicate 409 responses disclose account existence; assess enumeration defenses and
hashing concurrency/resource limits before public exposure. Generic 422 errors
favor privacy; the documented schema supplies field constraints.

Existing deployment blockers remain: six Astro advisories, Vercel adapter and hosting
eligibility, CI, private durable storage/ingestion, isolated live Qdrant test coverage,
database certificate-verification policy, clinical access/retention agreement and
Groq eligibility/capability gates. One existing Starlette/httpx deprecation warning
persists; no dependency migration was bundled into this milestone. Target December
17 remains conditional on all release gates. Stop after Phase 2.2.

Final verification: **70 backend tests passed, 0 skipped**, including all 37
existing tests and 33 new registration/password tests (175.24s). The five new live
integration cases include patient/doctor creation, normalized duplicates, simultaneous
duplicate requests and profile-failure rollback/retry. **5 frontend tests passed**.
Ruff lint/format, pip check, frontend ESLint/typecheck and git diff --check passed.
Live PostgreSQL and Qdrant readiness returned 200. Phase 2.2 is complete. No commit,
push, migration or development data change; stop before login/JWT/frontend auth.
