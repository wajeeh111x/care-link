# 0002: Zero-cost provider-independent AI direction

Date: 2026-12-03
Status: Superseded by 0006-groq-only-mvp.md (2026-12-03)

Historical decision retained below; its Ollama/provider-selection plan is no longer active.

## Context

The brief (pp. 7, 10-11) and plan (pp. 4, 6) name Claude. The user requires
zero-cost development, an initially free cloud LLM API and Ollama later.

## Decision

Follow the user's provider strategy. Keep future provider, endpoint and model IDs
configurable; introduce an adapter when AI work is authorized. Do not implement
the adapter or select/provision a service now. No paid fallback or billing-enabled
trial. Leave API credentials/model settings blank in .env.example.

## Alternatives

Hard-coding the brief's Claude identifiers conflicts with the cost constraint and
assumes unverified availability. Requiring Ollama now changes the user's sequence.

## Consequences

Verify free quotas, output capabilities, streaming, privacy and model availability
at the AI phase. Handle quota exhaustion explicitly without paid failover. Provider
choice must preserve grounding, patient isolation, citations and doctor approval.
Local embeddings are planned; no embedding or LLM package is installed now.
