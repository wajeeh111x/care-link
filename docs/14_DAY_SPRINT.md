# CareLink: 14-day MVP sprint

Planning baseline: December 3, 2026. Sprint: **December 4-17, 2026 inclusive**,
14 calendar days in Asia/Karachi. Target deployment: **December 17, 2026**.
December 3 completed foundations is now recorded as project Day 01; December 4 is
project Day 02 per the user. The daily table retains its original sprint-day numbering
(Dec 4-17), distinct from project day labels; the Dec 17 target is unchanged. Continue the existing repository
from Phase 1.4; retain completed backend/frontend/database infrastructure.
This replaces the proposed 6-8 week schedule, not the product's safety requirements.
One developer is the planning assumption; supervisor availability and daily hours
must be confirmed on Day 1. This is an aggressive target, not guaranteed delivery.

## Outcome and boundaries

Day 13 security/readiness evidence is tracked in `DAY_13_REPORT.md` and
`DEPLOYMENT_CHECKLIST.md`; public exposure remains conditional on those hard gates.

Deliver one coherent synthetic-data journey: patient registers, verified doctor is
found, appointment is booked, authorized doctor reviews history and completes the
visit, signs a SOAP report, patient downloads it, and doctor obtains a cited AI answer.
Four doctor-only AI capabilities remain in scope: history chat, pre-visit summary,
SOAP draft and longitudinal report. Implement thin versions before polishing.

No paid resources, billing-enabled trials, Docker or WSL. Native Windows/VS Code,
existing Python environment, Astro-only UI, TypeScript/Tailwind/vanilla scripts,
FastAPI modular monolith, SQLAlchemy/Alembic. No React or framework restart.
Postpone semantic doctor search, OCR/lab trends, reranking, video/payments,
voice-to-SOAP, patient-friendly rewriting, SSO/2FA, maps, insurance, FHIR and Kubernetes.
Do not silently drop required brief features; supervisor must explicitly approve
any functional reduction. Safety requirements below cannot be traded for schedule.

## Hosting and simple architecture

- Supervisor-selected destinations: FastAPI on **Render**, Astro on **Vercel**.
- Managed PostgreSQL is authoritative; managed Qdrant is a rebuildable index.
  Neon PostgreSQL 18 and Qdrant Cloud are provisioned with live connectivity verified;
  free-tier quotas, retention and deployment-region compatibility still need review.
- Use confirmed Neon PostgreSQL 18 development/test parity. Separate development and test databases, restricted roles, TLS in cloud.
- Replace the local-only Node deployment adapter with a supported Vercel Astro SSR
  adapter when deployment work is authorized; prove production output on Day 2.
  Remain Astro-only. Resolve Astro version/security conflict before public exposure.
- Private durable object storage for uploaded PDFs/images is required. Render's
  ephemeral app filesystem is not the record store. Select a genuinely free private
  storage option on Day 1; block uploads/deployment if none qualifies.
- Use a PostgreSQL-backed ingestion job table with bounded batches, retries and
  idempotent handlers initially; avoid Redis/Celery/microservices unless evidence
  requires them. Render free service restarts/sleep must not lose queued jobs.
  Test embedding memory limits early; no assumed free worker or always-on CPU.
- Provider-independent interface with Groq API as the sole MVP LLM provider. Verify free-tier quotas,
  model availability, streaming, structured output and retention policies. Fail
  clearly on exhausted quotas; never silently switch to paid APIs.
- Decide browser/API session architecture early: exact CORS, secure cookies, CSRF,
  SameSite and cross-site browser restrictions across Vercel/Render domains. A small
  same-origin proxy may be used if needed, with authorization still enforced in API.

## Daily delivery plan

Every day includes implementation, automated positive/negative tests, documentation,
review of generated code and a short done/next/blockers update. All future work below
is planned, not already completed. Owner: developer unless supervisor is specified.

| Day / date | Tasks and deliverable | Dependencies | Acceptance criteria |
| --- | --- | --- | --- |
| 1 / Dec 4 | Close Phase 1.4: native PG16 or approved managed development access, separate test DB, connectivity/migration checks; supervisor kickoff; hosting, storage and LLM eligibility matrix | DB credentials provided privately; supervisor/account owners | Two previously skipped integration tests run and pass; ready endpoint verified; no secrets tracked; owners and unresolved platform decisions documented |
| 2 / Dec 5 | Resolve Astro advisories/version approval; Vercel adapter build proof; Render startup/health/config proof; CI configuration and synthetic fixture scaffolding; minimal migrations and role model | Day 1 infrastructure decisions; upgrade and deployment-path authorization | Patched dependencies reviewed, frontend/backend builds pass; migration up/down on test DB; no public vulnerable deployment; approved source delivery method identified |
| 3 / Dec 6 | Registration/login/refresh/logout, password hashing, restricted admin bootstrap, patient/doctor profiles and verification UI | Day 2 schema; cookie/CORS/CSRF decision | Role escalation denied; pending doctors hidden; expired/revoked tokens rejected; rate limits tested; no public admin signup |
| 4 / Dec 7 | Patient ownership and appointment-linked access policy, audit events; verified doctor directory/profile with filters/sorting/pagination | Day 3 roles and verified profiles | Patient A cannot access B; admin lacks clinical access; unauthorized doctor denied; search hides unverified doctors; URL filters and pagination tested |
| 5 / Dec 8 | Weekly schedules/exceptions, computed UTC slots, book/cancel/reschedule/status transitions; thin patient/doctor UI | Day 4 authorization and directory | Full booking journey works; transaction/constraint concurrency and overlapping-slot tests pass; timezone and ownership checks pass |
| 6 / Dec 9 | Structured history/timeline, private PDF/image upload, validation and PDF text extraction | Day 5 access relationship; free private durable storage | API/UI and access tests implemented; durable storage across app restart remains blocked pending a zero-cost provider; synthetic data only |
| 7 / Dec 10 | Manual SOAP editor, draft/sign/addendum, completed-visit rule, patient signed PDF; post-visit reviews | Days 5-6 | One report per completed appointment; signed report cannot be edited; addendum audited; patient sees signed only; review limited to own completed visit |
| 8 / Dec 11 | Managed Qdrant collection, local/free embedding feasibility, durable ingestion jobs, hashing/chunking, update/delete/reindex | Day 7 records; Qdrant credentials and embedding memory budget | Idempotent retry/rebuild from PG; source deletion reflected; no lost jobs after restart; patient_id metadata and filters mandatory |
| 9 / Dec 12 | Patient-authorized hybrid retrieval, essential clinical context, citation mapping; initial 30+ golden Q&A corpus | Day 8 index and access rules | Missing patient filter impossible through shared retriever; cross-patient negative tests pass; hit@k measured; supervisor agrees threshold before AI acceptance |
| 10 / Dec 13 | Doctor-only Groq SSE chat and pre-visit summary; bounded timeouts, 429 handling and audit | Day 9 retrieval; verified Groq free-tier model | Every factual claim traceable to authorized source; absent evidence returns not-found; conflicts flagged; no fabricated values; patient AI calls denied |
| 11 / Dec 14 | Groq structured JSON SOAP draft and longitudinal report/PDF; doctor edit/sign integration | Day 10 grounding; manual SOAP flow | All four thin AI features work; drafts labelled; schema validation; no automatic signing; citation links enforce authorization; 10 manual evaluation reviews |
| 12 / Dec 15 | Full browser journey, privacy consent/export/deletion, audit viewer/metadata, specialties/admin reindex; failure/recovery and security hardening | Days 3-11 | End-to-end test passes; delete removes PG/file/vector/chat references per agreed policy; no forbidden reads; rate limits and upload abuse cases tested; updated eval recorded |
| 13 / Dec 16 | Release freeze, conditional Render/Vercel rehearsal, secrets/TLS/CORS/session/SSE checks, migrations/seed/rebuild/runbook | All release blockers closed; authorized eligible free accounts | Real deployed-origin smoke tests and recovery pass; no skipped required tests; quota/cold-start behavior documented; supervisor go/no-go with evidence |
| 14 / Dec 17 | Conditional deployment, final synthetic end-to-end demo, rollback verification and handover | Day 13 approval and all hard gates | Target environments reachable; patient-to-cited-doctor-answer journey demonstrated; release evidence, limitations, retention/expiry dates and ownership handed over |

## Non-negotiable release gates

- Every protected API route, file fetch, citation dereference and AI retrieval
  enforces patient-level authorization; UI hiding is not security. Doctor access
  lifecycle (cancelled/completed visits, historical access) agreed by supervisor.
- Patients cannot use AI; admins cannot read clinical notes by default. Passwords
  hashed; access/refresh lifecycle, CSRF/cookies, validation and rate limits tested.
- Only synthetic data; no secrets/client-exposed credentials or public clinical files.
  Audit clinical reads and AI calls with restricted access; define retention/deletion.
- Every AI factual claim has a valid source; not-found/conflict behavior evaluated.
  Reports stay drafts until explicit doctor review/signature; signed reports immutable.
- Booking concurrency and overlap protection, migrations/recovery, upload privacy,
  data deletion and cross-patient negative tests pass on real PostgreSQL/Qdrant.
- At least 30 golden Q&A pairs, hit@k, citation quality, 10 manual checks, zero observed
  cross-patient leaks. Numeric quality targets must be agreed Day 9, not invented later.
- Existing plus new automated tests, lint, formatting, type checks and production
  builds pass; required integration tests cannot be skipped to declare release ready.
- No unresolved release-critical security findings, paid resource requirements,
  unverified hosting eligibility or required-feature gaps at deployment.

## Blocker register (open unless evidence says otherwise)

| ID | Blocker / evidence | Owner and deadline | Closure evidence / contingency |
| --- | --- | --- | --- |
| B1 | Closed: live Neon development/test connectivity and Phase 2.1 migration verified Dec 4 | Developer | Separate DB tests and TLS/revision checks recorded in PHASE_2_1_REPORT.md |
| B2 | Last Astro audit: 6 findings (1 critical, 4 high, 1 low); required fixes beyond explicit Astro5 constraint | Developer + supervisor, decision Day 1, fix Day 2 | Approve supported Astro-only version/adapter upgrade and retest/audit; otherwise public deploy remains blocked |
| B3 | Vercel Hobby limited to personal/non-commercial use; supervisor/internship context does not establish eligibility | Supervisor/account owner, Day 1 | Written account/use eligibility and zero-cost plan confirmation; no assumption that synthetic demo means personal use; if ineligible, escalate target/budget conflict, do not buy Pro |
| B4 | Render free compute has sleep/resource/ephemeral-disk limits; free PG expires 30 days after creation | Developer/account owner, Day 1 | Confirm free account quotas, cold-start/SSE/embedding fit, retention and backup plan; select eligible non-expiring managed PG if required; never auto-upgrade |
| B5 | Managed PostgreSQL/Qdrant providers, credentials, TLS, regions, capacity and test separation not validated | Developer/account owner, Days 1-2 | Actual free plan checks and connection proof; document Qdrant inactivity/deletion limits and rebuild procedure |
| B6 | No approved durable private object-storage solution or resilient ingestion execution proof | Developer, choice Day 1 / proof Days 6-8 | Private upload/download, restart and queued-retry tests under free limits; no storing records on ephemeral app disk |
| B7 | Groq free-tier quotas, data policy, configured model and structured/SSE capabilities unconfirmed | Developer + supervisor, Day 1 / proof Day 10 | Groq free access proven using synthetic data; streaming/cancellation, timeout, 429 and JSON validation tests pass; no provider or paid fallback |
| B8 | Source delivery/CI ownership unresolved; existing no-GitHub-push constraint persists | Supervisor, Day 1 | Authorize a concrete deployment source path or supported local artifact path; do not assume repo push permission |
| B9 | Clinical access lifecycle, admin bootstrap, consent, retention/deletion, quality thresholds and review availability unresolved | Supervisor, Days 1/3/9 | Written requirements and testable acceptance; no permissive defaults for clinical access |
| B10 | Original brief MVP still largely unimplemented; four AI features plus records/privacy are a tight single-developer schedule | Developer + supervisor, daily | Daily demonstrated increments and requirement checklist; adjust target or obtain explicit scope decisions instead of weakening safeguards |

## Original brief coverage / outstanding work

All entries remain outstanding except foundation code already recorded in PROGRESS.

| Brief area | Sprint coverage | Retained requirement |
| --- | --- | --- |
| Accounts/roles (pp.4-5,12-13) | Days 3-4,12 | Patient/doctor/admin, verification, refresh/logout, least access, profiles and specialties |
| Discovery (p.5) | Day 4 | Search incl. typo tolerance, specialty/city/gender/language/fee/experience/rating/type/availability filters, sorting/pagination, public verified profiles |
| Booking/reviews (pp.5,9,12) | Days 5,7 | Availability/exceptions, computed slots, UTC, all statuses, concurrency, post-visit ratings |
| History/documents (p.6) | Days 6,12 | Conditions/allergies/medications/surgeries/family/lifestyle/vaccinations, timeline, private PDF/image uploads |
| SOAP (p.6) | Day 7 | One completed-appointment report, signing/addenda, patient PDF |
| RAG (pp.10-11) | Days 8-9 | All source types, dense+sparse retrieval, essential context, deterministic IDs/hashes, deletion and rebuild |
| Four AI features (pp.6,11) | Days 10-11 | Doctor chat, pre-visit summary, structured SOAP draft, longitudinal/date-range PDF with citations |
| Security/ops (pp.13-14) | Every day, Days 12-14 | Audit, consent/export/deletion, rate limits, tests/CI, seed/eval docs, one deployment and recovery |
| Working agreement (p.14) | Daily | Small focused changes, reviewed AI code/tests, ADRs, done/next/blockers; escalate after two hours |

The brief's React/Claude-specific choices are superseded by user decisions. Docker
is deferred; managed services replace local container dependencies for this sprint.
No original MVP requirement is reclassified as stretch without supervisor agreement.

## Risk handling and release decision

If blocked, continue independent test/documentation/UI work but do not falsely close
the gate. Escalate blockers immediately and revisit scope daily. Freeze features on
Day 13. If any hard gate remains open on December 17, deliver the verified local
synthetic demonstration, evidence and revised date; do not label it a deployed MVP.
The deployment target does not authorize spending, GitHub pushes or unsafe releases.
This planning update creates no resources and implements no new features.

## Hosting evidence checked December 3, 2026

- [Render free service limits](https://render.com/docs/free): free web services are
  preview-oriented; free Postgres has 1GB storage, one per workspace and 30-day expiry.
  Verify account quotas and expiration before choosing it for handover.
- [Vercel Hobby eligibility](https://vercel.com/docs/plans/hobby) and
  [terms](https://vercel.com/legal/terms): personal/non-commercial restriction.
- [Qdrant Cloud getting started](https://qdrant.tech/documentation/cloud/getting-started/):
  free single-node capacity and inactivity suspension/deletion constraints. Validate
  the chosen account; do not assume free embeddings/inference are included.

These public terms are not account-level approval. Recheck at provisioning and release.

## Groq implementation gates (supersedes generic LLM selection)

Day 1: confirm Groq free account eligibility, retention and quota limits without
making paid resources. Day 8-9: design the generation boundary alongside RAG;
no generation features before patient-scoped retrieval gates pass. Day 10: implement
Groq text streaming, client cancellation, bounded timeouts/retries, 429 Retry-After,
redacted errors and no paid/provider fallback. Test all failure paths. Day 11:
implement supported schema/JSON mode with Pydantic validation and doctor approval;
structured output may be non-streamed if the selected model requires that.
Day 12: rerun grounding/privacy evaluation and quota/error/JSON/cancellation tests.
Days 13-14: verify backend secret isolation, configured free model capabilities and
live synthetic SSE on Render/Vercel. Failure to verify Groq capabilities keeps B7 open.
No Ollama integration is scheduled in or after this sprint; later providers need a
separate scope decision. See ADR 0006 for the contract and acceptance tests.

## Day 02 checkpoint: Phase 2.2 (December 4)

User-authorized registration/password security subset implemented ahead of the
original daily table: patient/doctor only, Argon2id, validated normalized emails,
atomic profile creation, pending doctors and duplicate-race/rollback/privacy tests.
No login/JWT, frontend auth or public admin registration. Database schema remains
0001_users_profiles. See PHASE_2_2_REPORT.md for verification. Dec 17 target unchanged;
remaining identity controls, rate limits, email ownership and all release gates
are still required. Completion of this subset does not complete sprint Day 3.

## Day 03 checkpoint: Phase 3.7 (December 8)

Premium frontend redesign, doctor management/discovery UI and interactive Three.js
scenes were verified manually and through the frontend check/lint/test/build suite.
Backend models, ownership/RBAC, verification audit records and public visibility
tests remain covered by the existing API suite. Day 03 report: DAY_03_REPORT.md.
Neon connectivity and deployment eligibility remain release blockers.

Backend regression was subsequently completed on Day 03: 149 tests passed with 18
warnings in 560.46 seconds against `carelink_test`. The earlier 155 count was a
collection-output line count; actual pytest nodes are 149. The active pytest marker
configuration is `apps/api/pyproject.toml`. Starlette/httpx TestClient deprecation
warnings are documented maintenance work and were not suppressed.

Day 05/06 closeout remains gated by Neon-backed regression and authenticated browser
acceptance. Medical history navigation now links to `/patient/records` for the
consultation timeline; no database schema changes were made in this closeout.

## Day 04 checkpoint — appointment workflows (December 8-9, 2026)

## Day 05/06 checkpoint — medical history, documents and clinical access

Medical history APIs, private document management, appointment-authorized doctor
records and their Astro workspaces are implemented. Frontend checks passed on
December 11 (33 tests, strict check, lint and production build). Live backend
verification could not run because Python/psycopg cannot resolve the configured
Neon hostname. No fixture was created and no database data was modified; restore
DNS/connectivity before claiming live acceptance.

Phases 4.1-4.7 completed the appointment foundation, availability management and
slot generation, patient booking, doctor/patient lifecycle and audit history, and
the appointment frontend. This delivered much of the appointment work scheduled for
the following sprint day early. The detailed milestone and verification record is
`docs/DAY_04_REPORT.md`.

Reported results: **41 authentication tests**, **34 appointment integration tests**,
and **26 frontend tests** passed. The full backend regression was also reported as
passing manually, but a consolidated pytest total is not present in available output
and is intentionally not estimated. Alembic head `e7a8b9c0d123` and clean drift on
both `carelink_test` and `carelink_dev` are recorded. A later local attempt to rerun
live login/refresh integration could not resolve the configured test database host;
reconfirm connectivity before release.

Outstanding Day 04 gates: authenticated browser acceptance and cookie/network
inspection, credential rotation confirmation, production third-party-cookie handling,
and the existing Astro, hosting eligibility/limits, durable private storage and
privacy/release blockers in the register above. Do not call the MVP deployed until
the original release gates are satisfied.
Day 09–10 close: pre-visit and SOAP browser workflows are functionally demonstrated.
Open acceptance gates remain database-backed SOAP lifecycle authorization, live SOAP
narrative verification, field mapping and signed immutability tests. UI/performance
polish is deferred to Day 13.
### Session close — Day 11–13

Report/PDF, admin management, doctor workspace and component redesign work is locally
implemented. Verified frontend result: 34 tests passed, Astro check 0 errors, build
passed. Browser PDF verification, live backend/performance checks and credential
rotation remain release blockers; `usersPage` lint remains open.
