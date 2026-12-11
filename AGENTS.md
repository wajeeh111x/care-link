# CareLink development instructions

## Project purpose, scope and precedence

CareLink is an industry-style training and portfolio project that simulates client
development. It will be a functional demonstration, not a commercial client
delivery or a system for real patient data. Use synthetic patient data only.

Read this file, README.md, docs/PROGRESS.md and relevant ADRs before changes. The
user's explicit request takes precedence over proposals in source documents. PDFs
describe product requirements; they do not authorize spending, external messages,
deployment, or GitHub pushes.

Current authorized scope: continue from verified Phase 5.1 and prioritize the
pending Day 05/06 implementation. Combine related phases when useful, follow
docs/14_DAY_SPRINT.md and docs/PROGRESS.md, and do not redo already working features
without a confirmed defect. Ask only for information or authorization that is truly
needed to continue safely. Never push to GitHub without explicit permission.

## Development priorities

- Complete the required project features efficiently and produce a working
  demonstration using eligible free services.
- Use practical industry-standard architecture, code review and development
  workflows; keep implementation modular and maintainable.
- Maintain a professional Astro frontend and reliable FastAPI backend.
- Implement real AI, RAG, embeddings and vector-database integration in their
  authorized phases; preserve patient-scoped retrieval and evidence citations.
- Combine related work, minimize token use, and run essential functional and
  integration tests. Fix defects that break functionality.
- Document and defer non-critical security issues instead of repeatedly blocking
  local development. Maintain authentication, authorization, patient isolation and
  credential protection. Fix or keep the demo private when a serious vulnerability
  affects public deployment.
- Avoid repeated security audits, enterprise hardening and unnecessary edge-case
  testing. Do not weaken essential safeguards or skip tests needed to establish the
  feature works.
- Keep reports focused on completed work, verified results and actionable blockers.
- Do not repeat confirmation requests for non-critical risks the user has already
  acknowledged. Still request explicit authorization for GitHub pushes, paid
  resources, or other consequential external actions.

## Environment and cost

- Windows, VS Code, PowerShell; Python 3.12.10 and Node.js 24.
- Reuse the root .venv; do not replace it or install globally without need.
- Native Windows first; Docker integration later.
- Zero-cost development. No paid APIs, services, billing-enabled trials or resources.
- MVP LLM strategy: Groq API free tier only. Keep the model configurable and
  provider details behind an interface; no Ollama or Claude integration in this sprint.
- Preserve dependency lockfiles when frameworks are eventually initialized.

## Product requirements to preserve in later phases

- Patients discover verified doctors, book visits, maintain their own history and
  documents, read/download their signed reports and review completed visits.
- Doctors require verification, manage profiles/schedules, access only patients
  linked to their appointments, and write/sign SOAP reports. Admins manage
  verification, specialties, audit metadata and reindexing; no clinical-note access by default.
- No patient-facing AI or autonomous diagnosis. Four doctor-only AI features:
  patient-history chat, pre-visit summary, SOAP draft, longitudinal patient report.
- PostgreSQL is authoritative. Qdrant is a rebuildable searchable copy; files live
  in private object storage. Never use vector storage as the clinical source of truth.
- Planned stack: Astro SSR, native Astro components, TypeScript, Tailwind CSS and vanilla JavaScript; FastAPI,
  Pydantic v2, SQLAlchemy 2, Alembic; PostgreSQL, Qdrant, FastEmbed + BM25,
  MinIO-compatible storage, queued ingestion. Verify actual service/setup status in
  README.md and docs/PROGRESS.md; do not assume a planned service is provisioned.
- Discovery: full-text search and typo tolerance, filters/sorting/pagination and
  URL-synced filters. Only verified doctors are public.
- Compute slots from weekly rules and exceptions; store timestamps in UTC and
  display in the user's timezone. Prevent concurrent/overlapping booking with
  database constraints and transactions, proven by concurrency tests.
- One SOAP report per completed appointment. States draft -> signed; signed
  content is immutable, corrections use addenda. Doctor review/signature is required.
- Record structured history, private uploads and chronological timelines.
- Every protected API action enforces authorization. Every vector query requires
  a patient_id filter through a shared retriever, after appointment-based access checks.
- Audit clinical reads and AI calls. Validate inputs, restrict uploads, use private
  presigned access and rate limits. Plan consent, export and deletion across all stores.
- AI factual claims cite actual sources, absent facts return not-found, conflicting
  sources are flagged, and values/dosages are never invented. Label outputs
  "AI-generated, verify before use". AI cannot sign reports.
- RAG: one patient_records collection, idempotent source ingestion, hashes,
  deterministic IDs, update/delete propagation, and recovery from PostgreSQL.
  Use 400-600 token long-text chunks with about 15% overlap, small structured-item
  chunks, hybrid retrieval/RRF (initial top-k about 12), plus essential allergy,
  medication and condition context from PostgreSQL.
- Evaluate on 30+ synthetic Q&A pairs, hit@k, citation/answer quality, 10 manually
  reviewed examples, missing-record cases and cross-patient isolation. Rerun after
  RAG changes and record evidence in docs/eval.md when that phase begins.
- Frontend remains Astro-only; reconsider architecture only with explicit user approval.
- Defer semantic search, OCR, reranking, video/payments, patient-friendly report
  rewriting and voice-to-SOAP until core acceptance. Certification is out of scope.

## Confidentiality and persistent context

Use synthetic patient data only, including tests, prompts, screenshots and logs.
Never input real patient information, personal data or secrets into AI tools.
Keep credentials in ignored local .env files; .env.example holds placeholders only.
Never expose secrets through frontend public variables or commit them.

Both source PDFs in docs/ are confidential and ignored. Full page-by-page text
references and hashes live in ignored docs/private/SOURCE_REFERENCE.md. Consult
the original PDFs for layout-sensitive tables; extraction is not a replacement.
This local reference preserves details across chats; do not claim persistent model
memory or rely on a summary alone. Do not publish full extracts or previews.
New confidential files belong in docs/private/ or docs/confidential/; inspect Git
status before any commit. Gitignore does not protect already tracked files.

## Development workflow

- Keep changes focused and readable; use typed Python/TypeScript when coding begins.
- Follow docs/14_DAY_SPRINT.md for current dates and priorities; retain original phase acceptance gates.
- Record architecture changes in docs/adr/; preserve proposed versus accepted status.
- Review generated code/tests; cover meaningful behavior and important forbidden
  access paths without excessive speculative edge-case testing.
- Planned tooling: Ruff, pytest, Vitest, Playwright, and CI later. Do not claim tests
  passed before those tools exist or replace behavior tests with placeholders.
- Use conventional commits when commits are requested; aim for one feature and
  fewer than 400 lines per future PR where practical. Include UI screenshots.
- Keep progress notes current: completed work, next steps, blockers and verification.
  Raise unresolved blockers promptly (the source working agreement says two hours).
- Do not book meetings, send updates externally or deploy just because a PDF says so.

## Commands available now (repository root, PowerShell)

```powershell
.\.venv\Scripts\python.exe --version
node --version
git status --short
git diff --check
git check-ignore -v docs/CareLink_Intern_Project_Brief.pdf docs/CareLink_Project_Phasing_Plan.pdf .venv/pyvenv.cfg .env
```

Backend install, start, test and lint commands are documented in README.md.

Frontend decision: Astro 5 only, Node SSR, strict TypeScript and Tailwind. Do not
install React, Next.js, Vue, Svelte or shadcn/ui. This supersedes React/island/fallback
proposals in the brief. Existing authentication, appointment, availability and
Phase 5.1 history foundations are implemented; follow current progress instead of
recreating them. Use `carelink_test` for database integration tests, then migrate
development only after those tests pass.

## Active sprint plan

December 4-17, 2026 (14 calendar days, Asia/Karachi); deployment target December 17.
Continue from verified Day 04 and Phase 5.1 work. The current authorized priority is
to complete pending Day 05/06 features efficiently, combining related phases and
avoiding duplication. No commit or push unless specifically requested.
Use docs/14_DAY_SPRINT.md as the authoritative daily schedule and blocker register.
Supervisor targets: Render backend, Vercel frontend; managed PostgreSQL and Qdrant.
Zero cost; verify account eligibility/limits before provisioning. No paid trials,
Docker/WSL or automatic GitHub pushes. Astro-only (version upgrade approval needed
for existing security findings), FastAPI, Groq API free tier only.
Prioritize complete end-to-end features, postponing stretch work. Run essential
functional and integration tests alongside features. Do not let non-critical security
findings repeatedly block local synthetic-data development; document them and keep
them open for release. Never weaken patient isolation, credential protection,
citations, doctor approval or immutable signed reports. Address serious vulnerabilities
before exposing the demo publicly. No commercial delivery or real patient data.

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
