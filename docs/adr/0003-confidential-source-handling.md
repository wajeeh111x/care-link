# 0003: Local-only source documents and durable requirements context

Date: 2026-12-03
Status: Accepted

## Context

Both supplied PDFs are marked confidential/internal. The user requests retaining
their requirements while keeping confidential documents out of Git.

## Decision

Keep originals in docs and ignore docs/*.pdf. Store complete extracted page text,
page counts and SHA-256 hashes under ignored docs/private. Keep reusable project
rules in AGENTS.md, with CLAUDE.md directing tools to that canonical file. Use the
phase tracker for completion evidence, and original PDFs for exact visual tables.
Future confidential material goes in docs/private or docs/confidential.

## Alternatives

Committing sources would violate confidentiality. Relying on chat memory or a
short summary alone risks lost requirements. Ignoring all of docs would hide
the requested progress and architecture records.

## Consequences

The full references are local-only and will not accompany a future clone. An
authorized developer must obtain originals separately. Ignore rules are not access
control and do not untrack committed content; inspect the Git index before commits.
Never force-add confidential files, previews, credentials or environments.
