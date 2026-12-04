# Architecture decisions

Use sequential `NNNN-short-title.md` files based on TEMPLATE.md. Record context,
decision, consequences, alternatives, status and date. Distinguish accepted user
constraints from future proposals. Supersede old decisions explicitly instead of
silently rewriting history. Never include secrets or full confidential extracts.

| ADR | Decision | Status |
| --- | --- | --- |
| 0001 | Native Windows monorepo and limited Phase 1 scope | Accepted for current setup |
| 0002 | Zero-cost provider-independent AI direction | Superseded by 0006 |
| 0003 | Local-only confidential sources and durable context | Accepted |
| 0004 | FastAPI backend initialization; supersedes backend restriction in 0001 | Accepted |

Future ADR topics: clinical access lifecycle; schema deviations; ingestion queue;
Astro verdict after booking; confirmed LLM/embedding models; deployment/recovery.

- 0005: Astro-only frontend (accepted; supersedes React proposals).

- 0006: Groq-only MVP; provider-independent generation boundary (accepted).

- 0007: User/profile models and safe migration testing (accepted).

- 0008: Public registration, Argon2id and atomic profile creation (accepted).
