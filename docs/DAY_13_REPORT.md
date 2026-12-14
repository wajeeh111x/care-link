# Day 13 security and deployment report

## Verified controls

- Refresh rotation remains serialized with Web Locks and cross-tab handoff; replayed tokens revoke their family.
- Refresh cookies are HttpOnly, host-only, path-scoped, Secure/SameSite=None on HTTPS and Lax on local HTTP.
- Authenticated APIs require bearer tokens; role and appointment/patient ownership checks remain in the routers.
- Signed SOAP reports are immutable; corrections use addenda.
- AI Markdown is parsed with GFM `marked` and sanitized with DOMPurify before insertion.
- Uploads use multipart validation, private storage references and authenticated download routes.
- Secrets are excluded by `.gitignore`; anatomy attribution is shipped in `apps/web/public/models/ATTRIBUTION.md`.

## Verification

- Frontend check, lint, 34 tests and production build pass.
- `npm audit --omit=dev` could not reach the npm advisory service because DNS resolution for `registry.npmjs.org` failed.
- Live backend security/integration tests remain blocked when Neon DNS is unavailable.

## Release blockers

- Rotate any previously exposed development credentials before public deployment.
- Configure Render/Vercel environment variables and verify HTTPS cookie behavior in the deployed domains.
- Replace local document storage with durable private object storage; local disks are not a production persistence strategy.
- Re-run npm/Python dependency audits and live database/Qdrant checks from a network-enabled environment.

## Session close

The page-component redesign, anatomy viewer integration, authentication diagnostics,
doctor workspace polish and report route work are complete locally. Frontend check
reported 0 errors, 34 tests passed and production build passed. Authenticated browser
PDF verification was not completed; performance timings and live backend security
tests remain blocked by connectivity. Credential rotation remains a pre-deployment
blocker, and the existing admin `usersPage` lint error remains open.
