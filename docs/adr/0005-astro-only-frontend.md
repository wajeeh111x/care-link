# 0005: Astro-only frontend

Date: 2026-12-03
Status: Accepted by explicit Phase 1.3 request

Use Astro 5 SSR with the Node standalone adapter, strict TypeScript, Tailwind 4
via its Vite plugin, native Astro components and vanilla browser scripts.
No React, Next.js, Vue, Svelte or React-based shadcn/ui. This supersedes the
brief's React-island design and framework-switch decision gate.

Browser health checks call FastAPI directly using PUBLIC_API_BASE_URL, with a
five-second timeout and validated response. The backend's explicit localhost CORS
allowlist supports this. Public environment values are build-time, never secrets.
No authentication or other product features are introduced. The tradeoff is that
future interactive UI needs native components and deliberate state management.
