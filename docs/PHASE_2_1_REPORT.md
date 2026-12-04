# Phase 2.1 - User database models and migrations

Date: December 4, 2026 (project Day 02). Target deployment remains December 17.

## Repository review

Confirmed sole/latest commit 6cb91bd, 71 tracked files. Read project instructions,
README, progress/sprint and ADRs, backend application/tests/migrations, frontend
source/configuration, original brief profile fields and lock manifests. Excluded
secret environment contents and generated dependency/build trees from displayed
inspection. Untracked Untitled-1.ipynb was preserved; only notebook metadata read.
Manual Qdrant client/lifecycle/readiness and PostgreSQL18 compatibility retained.
Baseline regression: 23 backend and 5 frontend tests passed; pip check clean.
Python lock was stale: added installed qdrant-client, grpcio, h2/hpack/hyperframe,
numpy, portalocker, protobuf and urllib3 pins. Frontend manifest/lock matched.
No dependency install, framework change or frontend modifications.

## Implementation

New app/models/users.py and model exports define User, PatientProfile, DoctorProfile,
UserRole and VerificationStatus. Fields and design decisions in ADR 0007.
UUID, unique normalized email, explicit roles, timezone-aware creation timestamp,
active defaults, profile role constraints and cascade relationships. Doctor pending
by default, nonnegative fee/experience, rating and consultation checks, status/city
index. Patient demographics include nullable blood group and emergency contact.
Passwords have no repr/API exposure; ORM hash loading is deferred/raiseload. Future
auth must explicitly select hashes and return allowlisted schemas, never ORM objects.

Created frozen migration 0001_users_profiles, tests/test_user_models.py, and guarded
scripts/apply_phase_2_1.py. Updated migrations/env.py for model registration and
injected test connections; alembic.ini path_separator avoids the legacy warning.
Updated AGENTS.md, CLAUDE.md, README, PROGRESS, sprint, ADR index and dependency lock.

## Safe migration sequence

Generated schema diff in a unique schema inside carelink_test, rolling back all DDL.
14 live tests verified upgrade/downgrade/upgrade, metadata parity, defaults, UUIDs,
relationships, password deferred loading, cascade deletion, duplicate email/profile,
invalid roles/status/blood/consultation, orphan/wrong-role profiles and negative values.
Each fixture rolls back its isolated schema; no public test data is deleted.
After all passed, guarded script upgraded carelink_test then carelink_dev, requiring
expected names, TLS and known revisions. It refuses unversioned existing tables.
First guard attempt stopped before DDL due to an incorrect psycopg TLS attribute;
corrected to pgconn.ssl_in_use and reran successfully. Both migrations committed.
No development downgrade, synthetic accounts, unrelated tables or secrets created.

## Commands executed

- git status --short; git log -3 --oneline; git ls-files; git diff --stat; git diff --check.
- Get-Content / Get-ChildItem for source and guidance (no .env values printed).
- .venv/Scripts/python.exe -m pip freeze --exclude-editable; -m pip check.
- .venv/Scripts/python.exe -m pytest apps/api/tests --tb=no (baseline/final).
- .venv/Scripts/python.exe -m pytest apps/api/tests/test_user_models.py --tb=short.
- .venv/Scripts/python.exe -m ruff check apps/api; -m ruff format --check apps/api.
- Ruff format/import fixes and separate script checks; a combined explicit-config
  trial changed import classification and failed, so canonical per-project commands
  were used and passed without rewriting unrelated code.
- npm --prefix apps/web test; npm --prefix apps/web run check; npm --prefix apps/web run lint.
- Programmatic Alembic revision/upgrade/downgrade with injected test connection.
- .venv/Scripts/python.exe scripts/apply_phase_2_1.py (guarded test then dev).
- Read-only revision/TLS/count checks plus TestClient live DB/vector readiness.

## Verification

Initial 14 new tests passed in 131.77s. Final full-suite results appended below.
Frontend 5 tests pass; Astro check zero errors/warnings/hints; ESLint passes.
Backend Ruff and format pass; pip check clean. Existing Starlette/httpx warning
remains. No GitHub push, commit, paid resource or business API added.

## Remaining requirements

Specialties/join tables, normalized doctor languages and discovery search vectors
are deferred to the discovery/profile milestone (explicit ADR decision). Full email
validation/password hashing and auth endpoints belong to next milestone. Clinical
access rules are not implemented by these persistence models alone. Foundation
blockers: Astro advisories, hosting eligibility/adapter, CI, private storage/queue,
Groq capabilities, access/retention agreement and enforced certificate verification.

Final verification: **37 backend tests passed, 0 skipped**, 1 existing Starlette/httpx
warning (142.86s); **5 frontend tests passed**. Backend/script lint and formatting,
frontend typecheck/ESLint, pip check and git diff --check passed. Both test and
development have committed revision 0001_users_profiles over TLS with zero users.
PostgreSQL /api/v1/ready and Qdrant /api/v1/vector/ready returned HTTP 200 against
live configured services. Phase 2.1 complete; stop before authentication endpoints.
