# 0008: Public registration and password security

Date: 2026-12-04
Status: Accepted for Phase 2.2

## Decision

Use maintained argon2-cffi with the explicit RFC_9106_LOW_MEMORY profile (Argon2id,
64 MiB, 3 iterations, parallelism 4, 16-byte salt, 32-byte hash). Library-generated
salts make equal passwords produce different hashes. Reusable verification fails
closed for mismatch/malformed hashes. No login or rehash-on-login flow is added yet.
Parameters follow the [official argon2-cffi documentation](https://argon2-cffi.readthedocs.io/en/stable/parameters.html).

Accept 15-128 characters without trimming passwords or imposing composition rules.
Reject blank-only, NUL and invalid Unicode. SecretStr masks model representations;
the registration route separately sanitizes validation failures because Pydantic
errors may include raw inputs even when secret field types are used.

Use Pydantic EmailStr/email-validator (syntax only, no DNS checks). Normalize and
lowercase the complete email consistently with the existing database constraint.
Reject unknown fields at both account and profile levels. Discriminate patient and
doctor inputs by literal role. Require full_name for both, license_no for doctors;
other allowed fields follow ADR 0007 nullability with bounded input lengths.

Hash before opening the transaction. User and matching profile flush/commit in one
explicit session transaction; all persistence failures roll it back. PostgreSQL's
existing unique email constraint arbitrates concurrent registrations, avoiding a
check-then-insert race. Identify duplicate email by SQLSTATE and constraint name,
never exception text. Return 409 for duplicates and generic 503 for persistence
failures without logging exception details. No schema migration is needed.

Public admin registration is impossible through this schema. Server sets new doctors
pending and active users via existing defaults; clients cannot supply identity,
active/status/rating/hash fields. Explicit response construction never exposes ORM
objects, hashes or passwords. No tokens/sessions are issued. CORS allows GET/POST
only for configured origins, without credentials; it is not authorization.

## Consequences and gates

Tests use only carelink_test. Unique schemas are committed so concurrent connections
observe the same tables; teardown removes only the generated schema. Existing public
test data and carelink_dev are untouched. Test interruption may leave an isolated
schema requiring deliberate cleanup. Baseline migration tests still verify parity.

Duplicate 409 responses disclose account existence; email ownership verification
and abuse/rate-limit policy remain required before public deployment. Benchmark and
bound concurrent hashing on Render before release (each hash uses 64 MiB). No real
data, login/JWT, mail delivery, admin provisioning or frontend authentication now.
These controls are not a complete production authentication system. Future login
should check hash parameters and rehash after successful verification if changed.
