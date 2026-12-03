# 0006: Groq-only MVP with a provider-independent generation boundary

Date: 2026-12-03
Status: Accepted by user; supersedes ADR 0002

## Decision and scope

Groq API free tier is the **sole MVP LLM provider**. No Ollama installation,
adapter, fallback or sprint task. No Claude API integration. Future providers may
be proposed separately, without changing retrieval; they are not current deliverables.
Keep Astro-only/FastAPI, managed PostgreSQL/Qdrant and synthetic data constraints.
This change updates documentation/configuration examples only. Do not install an
LLM SDK, call Groq or implement AI until the RAG phase and its authorization gates.

## Provider-independent design (implement during RAG/AI work)

RAG owns authorization, patient filtering, retrieval, prompt/source assembly and
citation verification. A small generation interface accepts messages, generation
limits and optional JSON schema; exposes text streaming and structured generation;
and returns normalized results, usage and typed errors. Only the Groq adapter is
implemented for the MVP. Do not spread SDK types through routers/retrievers.
Embeddings remain a separate interface; choosing Groq does not change the embedding
model, Qdrant dimensions or ingestion design. No framework-heavy orchestration needed.

## Configuration and key handling

LLM_PROVIDER=groq, LLM_BASE_URL=https://api.groq.com/openai/v1, LLM_MODEL configurable,
GROQ_API_KEY secret. The model/key are blank in .env.example. No specific model is
promised free or capable until account-level verification. Do not auto-select another
provider/model on errors. Validate the backend endpoint to avoid sending keys to an
untrusted host. Keys exist only in ignored backend .env or Render secret settings;
never Vercel client environment, browser requests, logs, traces, source or fixtures.
Use redacted errors and secret settings fields. Never commit a populated example.

## Streaming, timeouts and rate limits

Text chat uses Groq streaming, normalized to FastAPI SSE and native browser events.
Authenticate/authorize and retrieve before generation; cancel upstream work when the
client disconnects. Send explicit completion/error events; interrupted text remains
incomplete, never a signed or accepted report. Do not restart an already-visible
stream automatically and duplicate output. Validate citations on final output;
streamed tokens are provisional, never trusted clinical facts.

Bound connect/read/overall deadlines (proposed 5/30/60 seconds), output tokens
(initial 1024, configurable per validated feature needs), concurrency and retry count
(max two retries within the overall deadline). Honor Retry-After on 429; if it exceeds
the deadline, fail with a sanitized retry-later response. Use jittered backoff for
eligible transient errors before output starts, not endless retries. Do not retry
invalid credentials, unsupported model/schema or permanent request errors. Normalize
provider 429/timeout/unavailable errors without exposing keys/prompts. SDK retries
must not multiply application retries. Cache only with strict patient/access scope.
No paid overflow, billing-enabled upgrade, model/provider fallback or quota bypass.

## Structured JSON

Use JSON Schema structured output only when supported by the configured model.
Verify streaming and structured-output compatibility separately; do not assume they
can be combined. Groq documentation currently states Structured Outputs does not support streaming;
use non-streamed schema generation for SOAP/reports while chat streams. Recheck
this limitation against the configured model during implementation.
If schema mode is unavailable, explicitly configure supported JSON-object mode and
validate with Pydantic; JSON syntax alone is not schema correctness. If neither mode
meets the contract, report capability failure and keep manual SOAP available.
Reject malformed, truncated, missing-field or semantically invalid outputs. Never
silently save invalid output, invent values, drop citation checks or auto-sign.
Doctor reviews/edits/signs every report. Every factual AI statement cites authorized
sources; absent evidence returns not-found, and contradictions are flagged.

## Tests and acceptance

Use mocked provider transports for automated unit tests; live checks use synthetic
data within confirmed free quotas. Cover chunks/completion, interrupted stream,
client cancellation, connect/read/total timeout, 429 Retry-After and retry exhaustion,
5xx, 401/non-retryable errors, unsupported model/mode, valid/invalid/truncated JSON,
redaction and zero cross-patient leakage. Track actual configured-model capabilities
and quota evidence. Groq account/data-retention eligibility remains an open blocker.
No skipped authorization/citation/doctor-review tests to meet December 17.

## References

- https://console.groq.com/docs/text-chat
- https://console.groq.com/docs/rate-limits
- https://console.groq.com/docs/structured-outputs

Documentation checked December 3, 2026; recheck model/account capabilities at use.
