# CareLink Day 04 report — Appointment foundation and workflows

**Report date:** December 9, 2026 (Asia/Karachi)
**Scope:** Phases 4.1-4.7, continuing from the existing Day 03 baseline.
**Data:** Synthetic data only. No deployment, commit, push or paid resource was made.

## Delivered

### PostgreSQL appointment foundation

- Added timezone-aware appointments linked to patient and doctor profiles, weekly
  availability rules, date-specific availability exceptions, appointment metadata
  and status-history audit events.
- Added schedule duration/timezone validation, indexes and constraints.
- PostgreSQL GiST exclusion constraints protect active appointment ranges for both
  doctor and patient identities. Booking rechecks availability in its transaction
  and returns HTTP 409 on conflicts; protection covers concurrent requests.
- Revisions: `b4d5e6f7a801` appointment foundation,
  `c5e6f7a8b901` slot duration, `d6f7a8b9c012` patient overlap protection, and
  `e7a8b9c0d123` lifecycle status history. The final recorded Alembic head is
  `e7a8b9c0d123` on both `carelink_test` and `carelink_dev`; migration application
  was test-first and drift checks were reported clean.

### APIs and security behavior

- Verified doctors manage their own weekly availability and date exceptions;
  public slot generation exposes only active, verified doctors and excludes blocked,
  past and booked times.
- Patients book from session-derived identity. Appointment lists/details enforce
  patient and doctor ownership. Pagination and response schemas are bounded and
  avoid unrelated/private profile data.
- Doctor lifecycle actions include confirm, start, complete, cancel and no-show;
  patient/doctor cancellation records actor, reason and timestamp. Invalid/terminal
  transitions are rejected and each successful transition is auditable.
- Session restoration now precedes protected frontend API calls. Refresh is
  single-flight in a tab and serialized through Web Locks across tabs, with an
  in-memory BroadcastChannel handoff. Browsers without Web Locks fail closed before
  sending a refresh cookie. Access tokens are not persisted in local storage.
- Database error responses are generic; application logs record only the database
  exception class. Pytest diagnostics redact credential-bearing URLs and secret
  fields. JWT, CSRF, RBAC and server-side ownership controls remain enabled.

### Frontend

- Doctor workspace: weekly schedule create/edit/delete, timezone and duration fields,
  blocked-period create/remove, and appointment month, week and 24-hour day views.
- Patient workspace: monthly booking calendar, real available-slot requests,
  consultation type, UTC payload, confirmation, duplicate-submit prevention and
  409 conflict refresh; patient appointment list/cancellation is available.
- Lifecycle cards show timezone-aware times, status and only status-permitted
  actions. Existing premium dark theme and Three.js scenes were retained.

## Verification evidence

- **Frontend, locally verified:** `npm run check` reported 0 errors/warnings/hints;
  lint passed; **26 tests passed**; production build passed. Vite still reports the
  existing Three.js chunk above its 500 kB advisory threshold.
- **Authentication and appointment integration results, user-reported:** 41
  authentication tests and 34 appointment integration tests passed. The user also
  reports that the full backend regression passed manually. The available record has
  no single aggregate backend pytest total; none is inferred or added here.
- **Additional local backend subset:** 37 non-integration auth/database tests passed;
  5 integration tests were deselected. Ruff lint/format passed. A later targeted
  login/refresh integration rerun could not initialize because the configured
  `carelink_test` hostname did not resolve. Therefore live database auth verification
  is not claimed from that rerun.
- Alembic head and drift status above reflect the latest recorded test-first and
  development migration verification. Recheck live connectivity before release.
- Browser testing of authenticated login, hard reload, multi-tab refresh, doctor
  scheduling, patient booking, desktop/mobile layouts and actual cookie transmission
  remains unconfirmed for this Day 04 UI increment. Do not treat automated tests as
  browser acceptance.

## Outstanding release blockers

1. **Credential rotation:** rotation after the previously disclosed credential-bearing
   diagnostic output is not confirmed. Rotate the affected Neon credential through
   the provider console, update ignored local configuration securely, and verify
   connection without printing values.
2. **Database connectivity:** the latest local auth integration attempt failed during
   fixture setup on test-host DNS resolution, despite the user-reported manual backend
   regression. Stable `carelink_test` connectivity and a live login/refresh rerun are
   required.
3. **Browser/session acceptance:** verify cookie transmission and login, navigation,
   reload and simultaneous tabs on `127.0.0.1`; test the real Vercel/Render origin
   configuration when authorized. Production `SameSite=None; Secure` may be blocked
   by third-party-cookie restrictions; a same-origin proxy remains unevaluated.
4. **Deployment platform:** Astro security advisories and Astro/Vercel adapter
   compatibility, Vercel Hobby eligibility, Render free-tier limits/cold starts,
   managed database/Qdrant limits and deployment source permission remain open.
5. **MVP features and privacy gates:** patient history/documents, SOAP reports,
   RAG/Groq capabilities, durable private object storage/ingestion, consent/retention/
   deletion policies, CI, and the original brief's remaining acceptance criteria are
   not delivered by Day 04.

No deployment readiness or complete MVP claim is made. Continue with the next approved
milestone only after the Day 04 connectivity, credential and browser checks are closed
or explicitly carried as blockers.
