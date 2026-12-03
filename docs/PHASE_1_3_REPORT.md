# Phase 1.3 frontend report

Date: 2026-12-03. Local development milestone complete; stopped here.

## Changes

Astro 5 with Node standalone SSR; strict TypeScript; Tailwind 4 Vite integration;
central styles/tokens; reusable layout, feature card and health indicator; responsive
healthcare landing page; environment-based API client with five-second timeout,
validated responses and retry. No React, Next.js, Vue, Svelte or shadcn/ui installed.
No auth, booking, database, AI, Docker, WSL or paid services. No GitHub push.

Frontend files created:

- apps/web/.env.example
- apps/web/astro.config.mjs
- apps/web/eslint.config.js
- apps/web/package-lock.json
- apps/web/package.json
- apps/web/tsconfig.json
- apps/web/tests/api.test.ts
- apps/web/src/components/FeatureCard.astro
- apps/web/src/components/HealthStatus.astro
- apps/web/src/layouts/BaseLayout.astro
- apps/web/src/lib/api.ts
- apps/web/src/pages/index.astro
- apps/web/src/styles/global.css

Updated AGENTS.md, CLAUDE.md, README.md, docs/PROGRESS.md and docs/adr/README.md.
Created docs/adr/0005-astro-only-frontend.md and this report.

## Checks and commands

From repository root: npm --prefix apps/web install; npm --prefix apps/web run check;
npm --prefix apps/web run lint; npm --prefix apps/web test;
npm --prefix apps/web run build; npm --prefix apps/web audit --json;
npm --prefix apps/web install -D vitest@latest; git diff --check.
Backend: .venv/Scripts/python.exe -m pytest apps/api/tests and -m ruff check apps/api.

Five frontend tests pass (configured URL, valid health, invalid JSON/body, HTTP failure,
network failure). All 11 backend tests pass, with the existing Starlette/httpx warning.
Astro check: zero errors/warnings/hints. ESLint and backend Ruff pass. SSR build passes.

Production server and Uvicorn were launched on localhost ports 4321/8000 using
hidden Windows processes. HTTP page returned 200. Installed Edge via bundled
Playwright verified actual browser-to-backend connectivity, disconnected state,
loading state and retry recovery. Desktop 1440px and mobile 390px screenshots were
inspected; no horizontal overflow. A clipped illustration label was corrected.
Verification helpers/screenshots are local-only under ignored tmp/. Servers stopped.

## Dependency risk / blocker

npm audit reports six remaining findings: one critical, four high, one low, affecting
Astro 5 and its adapter/transitive dependencies. Updating Vitest to 5.1.2 removed
three findings. Reported full fixes require upgrading beyond the explicitly requested
Astro 5 major; no force-upgrade was performed. This is a public-deployment blocker,
not a failed local build. ESLint 9 and tsconfck also emit maintenance warnings.
Keep servers on loopback. Framework upgrade requires a future architecture decision.

## Configuration

apps/web/.env.example documents PUBLIC_API_BASE_URL. Astro uses app-local .env;
root .env remains backend configuration. Public values are build-time and contain
no secrets. Backend CORS permits localhost/127.0.0.1 port 4321 by default.

Official references: https://docs.astro.build/en/guides/integrations-guide/node/
and https://docs.astro.build/en/guides/styling/ .
