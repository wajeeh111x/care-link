# 0004: FastAPI backend initialization

Date: 2026-12-03
Status: Accepted by the user's Phase 1.2 request

## Context and decision

This supersedes ADR 0001's framework restriction for the backend only. Initialize
FastAPI in apps/api using the existing Python 3.12 root environment. Keep an app
factory, centralized Pydantic Settings, separate routers and response schemas.
Expose only GET /api/v1/health, Swagger /docs and OpenAPI /openapi.json.

Read the root .env by absolute source-relative path so working directory does not
change configuration. Environment variables override dotenv; ignore unrelated
shared dotenv keys. Require explicit CORS origins, allow GET without credentials.
Use injectable settings to isolate tests from local configuration.

## Consequences and alternatives

The health route checks process liveness only. No database, authentication, booking,
RAG or AI dependencies are introduced. Native Uvicorn needs neither Docker nor WSL.
A module-level app would load configuration during test imports; the factory avoids
that side effect. Frontend and remaining Phase 01 gates remain pending.

References: https://fastapi.tiangolo.com/tutorial/cors/ and
https://docs.pydantic.dev/latest/concepts/pydantic_settings/ .
