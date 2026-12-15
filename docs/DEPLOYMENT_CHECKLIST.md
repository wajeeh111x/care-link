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

## Optional Vercel backend project

- Root directory: `apps/api`.
- Entry point: `api/index.py`, exporting `app = create_app()`.
- Runtime: Python 3.12 with Fluid Compute enabled in the project settings.
- Health check: `/api/v1/health`.
- Set `DATABASE_URL`, `CORS_ORIGINS`, JWT, Supabase, Qdrant and Groq values only
  in Vercel environment settings. Never commit them.
- Set `INDEXING_WORKER_ENABLED=false`; the continuous lifespan worker is for
  Render/local processes. Durable jobs require a bounded authenticated processor
  invocation or Render worker until a Vercel Cron/Workflow is authorized.
- Vercel Functions cap request/response bodies at 4.5 MB. Route larger private
  document uploads directly through Supabase signed uploads; keep extraction and
  indexing server-side after storage confirmation.
- FastEmbed caches must use `/tmp` and are ephemeral; PostgreSQL/Qdrant remain
  authoritative external services.

## Data and operations

- [ ] PostgreSQL remains the source of truth; verify current Alembic head and drift.
- [ ] Qdrant collection and payload indexes verified; patient filter enforced on every retrieval.
- [ ] Replace local document storage with durable private object storage and retention/backup policy.
- [ ] Keep model caches out of Git and provision FastEmbed cache deliberately if needed.
- [ ] Run `npm audit` and Python auditing from a network-enabled environment; review advisories without automatic breaking upgrades.
- [ ] Complete synthetic-data smoke tests for patient, doctor and admin roles.

## Public-demo blockers

- Credential rotation, durable document storage, deployed HTTPS cookie verification, dependency audit completion and live Neon/Qdrant/Groq smoke tests remain required before public exposure.
