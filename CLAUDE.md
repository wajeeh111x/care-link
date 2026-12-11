# CareLink instructions for Claude

Read and follow AGENTS.md as the canonical project requirements and development
rules. Also read README.md, docs/PROGRESS.md and relevant docs/adr/ records before work.
Keep project rules in AGENTS.md rather than maintaining conflicting duplicates here.

- Current work follows the active scope in AGENTS.md and docs/PROGRESS.md. Continue
  from verified Phase 5.1; prioritize pending Day 05/06 features and avoid repeating
  completed authentication, appointment or history-model work.
- Windows/PowerShell, Python 3.12.10, Node.js 24; reuse the root .venv.
- Synthetic patient data only. Zero budget. No paid services or GitHub push.
- Groq API free tier is the sole MVP LLM provider; model remains configurable.
- Source PDFs and docs/private/SOURCE_REFERENCE.md are confidential, local-only
  references. Read them for exact details; never publish extracts or secrets.
- User instructions override source-document proposals. Track actual completion,
  limitations and future phase gates in docs/PROGRESS.md; record decisions in ADRs.
- CareLink is a training/portfolio functional demonstration, not commercial delivery.
  Use synthetic patient data only. Combine related phases, minimize token use, run
  essential feature tests, defer documented non-critical security blockers during
  local development, and preserve authentication, patient isolation and secrets.
- Never expose credentials. Address serious vulnerabilities before public demo use.
- No GitHub push without permission; no paid services or unapproved resource creation.
- Follow the PowerShell inspection commands in AGENTS.md. Backend commands are in README.md.

Frontend decision: Astro 5 only, Node SSR, strict TypeScript and Tailwind. Do not
install React, Next.js, Vue, Svelte or shadcn/ui. This supersedes React/island/fallback
proposals in the brief. Authentication, appointment and Phase 5.1 history foundations
already exist; use AGENTS.md and docs/PROGRESS.md as current status. Run database
integration tests on `carelink_test` and migrate development after successful tests.

## Active sprint plan

December 4-17, 2026 (14 calendar days, Asia/Karachi); deployment target December 17.
Continue from verified Day 04 and Phase 5.1. Current priority is pending Day 05/06
features, combining related work and avoiding duplication. No commit or push unless
specifically requested.
Use docs/14_DAY_SPRINT.md as the authoritative daily schedule and blocker register.
Supervisor targets: Render backend, Vercel frontend; managed PostgreSQL and Qdrant.
Zero cost; verify account eligibility/limits before provisioning. No paid trials,
Docker/WSL or automatic GitHub pushes. Astro-only (version upgrade approval needed
for existing security findings), FastAPI, Groq API free tier only.
Prioritize complete end-to-end features, postponing stretch work. Run essential
functional and integration tests. Document and defer non-critical security findings
during local synthetic-data development. Preserve patient isolation, credential
protection, citations, doctor approval and immutable signed reports; address serious
vulnerabilities before public demo use. This is not commercial delivery and uses no
real patient data.

Groq MVP rules: follow docs/adr/0006-groq-only-mvp.md. Only Groq free tier;
LLM_MODEL configurable; GROQ_API_KEY backend-only and never committed. Keep generation
behind a provider-independent interface. Streaming, bounded timeouts/retries, 429
handling and capability-aware validated JSON are required in the RAG/AI phase,
not implemented now. No Ollama/Claude integrations or fallback in the MVP.

Registration rules: no public admin registration; reject unknown request fields.
Doctors start pending. Hash passwords using Argon2id; never log request bodies,
passwords, hashes or database exception details. Return explicit response schemas
and sanitized validation errors. PostgreSQL uniqueness arbitrates email races;
create user and profile in one transaction. See docs/adr/0008-registration-security.md.
