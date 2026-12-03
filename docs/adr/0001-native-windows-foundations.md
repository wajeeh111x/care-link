# 0001: Native Windows monorepo and limited foundations scope

Date: 2026-12-03
Status: Accepted for current setup

## Context

The brief (pp. 7-9) suggests a frontend/API monorepo. The plan (p. 2) includes
frameworks, databases, Docker and CI in Phase 01. The user's current request is
limited to repository foundations and explicitly defers databases and Docker.

## Decision

Use apps/web and apps/api with application-local tests, root tests/e2e, docs/adr,
scripts and a reserved infra directory. Create placeholders only. Reuse the existing
root Python 3.12.10 environment and Node.js 24 on native Windows/PowerShell.
Do not install frameworks/services, add migrations, implement features or push.
Keep PostgreSQL authoritative and Qdrant rebuildable as future design constraints.

## Alternatives

Immediate Docker/full-stack scaffolding follows the plan but conflicts with the
user's scope. Separate repositories add coordination overhead. Premature shared
packages add structure without shared code.

## Consequences

The requested repository subset is complete, but the plan's Phase 01 runnable-stack
gate remains pending. There is no start command or automated runtime suite yet.
Record and authorize the next runtime increment before implementing it. Integrate
Docker later; retain the planned Astro review after discovery and booking.
