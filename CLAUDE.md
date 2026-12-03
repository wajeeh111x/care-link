# CareLink instructions for Claude

Read and follow AGENTS.md as the canonical project requirements and development
rules. Also read README.md, docs/PROGRESS.md and relevant docs/adr/ records before work.
Keep project rules in AGENTS.md rather than maintaining conflicting duplicates here.

- Current work is Phase 1.4 PostgreSQL configuration, SQLAlchemy sessions, Alembic and readiness.
  No auth, business tables, booking, RAG or AI implementation; no Docker or WSL.
- Windows/PowerShell, Python 3.12.10, Node.js 24; reuse the root .venv.
- Synthetic patient data only. Zero budget. No paid services or GitHub push.
- Groq API free tier is the sole MVP LLM provider; model remains configurable.
- Source PDFs and docs/private/SOURCE_REFERENCE.md are confidential, local-only
  references. Read them for exact details; never publish extracts or secrets.
- User instructions override source-document proposals. Track actual completion,
  limitations and future phase gates in docs/PROGRESS.md; record decisions in ADRs.
- Follow the PowerShell inspection commands in AGENTS.md. Backend commands are in README.md.

Frontend decision: Astro 5 only, Node SSR, strict TypeScript and Tailwind. Do not install React, Next.js, Vue, Svelte or shadcn/ui. This supersedes all React/island/fallback proposals above and in the brief. Phase 1.4 authorizes database infrastructure only; tests require a separate PostgreSQL database. Follow the current authorized scope.

## Active sprint plan

December 4-17, 2026 (14 calendar days, Asia/Karachi); deployment target December 17.
Continue from Phase 1.4; live database verification remains blocked. Current request
is planning/documentation only, not permission to implement all future features.
Use docs/14_DAY_SPRINT.md as the authoritative daily schedule and blocker register.
Supervisor targets: Render backend, Vercel frontend; managed PostgreSQL and Qdrant.
Zero cost; verify account eligibility/limits before provisioning. No paid trials,
Docker/WSL or automatic GitHub pushes. Astro-only (version upgrade approval needed
for existing security findings), FastAPI, Groq API free tier only.
Prioritize complete end-to-end thin features, postponing stretch work. Tests and
security accompany every feature. Never weaken patient isolation, citations, doctor
approval, immutable signed reports or privacy to meet the date. If release gates
fail, report a blocked deployment and revised plan, not a successful MVP release.

Groq MVP rules: follow docs/adr/0006-groq-only-mvp.md. Only Groq free tier;
LLM_MODEL configurable; GROQ_API_KEY backend-only and never committed. Keep generation
behind a provider-independent interface. Streaming, bounded timeouts/retries, 429
handling and capability-aware validated JSON are required in the RAG/AI phase,
not implemented now. No Ollama/Claude integrations or fallback in the MVP.
