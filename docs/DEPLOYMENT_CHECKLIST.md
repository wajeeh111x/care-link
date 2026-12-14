# CareLink deployment checklist

## Render backend

- [ ] Configure Python 3.12 build and Uvicorn/Render start command.
- [ ] Set `DATABASE_URL`, `TEST_DATABASE_URL` only in non-production environments, `JWT_SECRET`, `CORS_ORIGINS`, `GROQ_API_KEY`, `LLM_MODEL`, Qdrant settings and indexing-worker settings.
- [ ] Set CORS to the exact Vercel HTTPS origin; keep credentials enabled.
- [ ] Verify HTTPS refresh cookies (`Secure`, `HttpOnly`, `SameSite=None`, scoped path) and CSRF trusted-origin checks.
- [ ] Apply and verify Alembic migrations before serving traffic.

## Vercel frontend

- [ ] Use Astro Node SSR adapter/start command supported by the selected Vercel runtime.
- [ ] Set `PUBLIC_API_URL` to the HTTPS Render `/api/v1` URL; never expose Groq, JWT or database secrets.
- [ ] Verify direct navigation, refresh, login, logout and cross-origin credentials.

## Data and operations

- [ ] PostgreSQL remains the source of truth; verify current Alembic head and drift.
- [ ] Qdrant collection and payload indexes verified; patient filter enforced on every retrieval.
- [ ] Replace local document storage with durable private object storage and retention/backup policy.
- [ ] Keep model caches out of Git and provision FastEmbed cache deliberately if needed.
- [ ] Run `npm audit` and Python auditing from a network-enabled environment; review advisories without automatic breaking upgrades.
- [ ] Complete synthetic-data smoke tests for patient, doctor and admin roles.

## Public-demo blockers

- Credential rotation, durable document storage, deployed HTTPS cookie verification, dependency audit completion and live Neon/Qdrant/Groq smoke tests remain required before public exposure.
