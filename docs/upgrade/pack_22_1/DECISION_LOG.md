# Decision Log

Append decisions; never erase superseded entries.

## D-001 — Retain current local VLM
Use the currently configured `qwen2.5vl:3b` via Ollama for this release. No model downloads or replacements. This isolates the inference-path issue.

## D-002 — Preserve deterministic baseline
Keep existing PDF extraction, OCR, OpenCV and deterministic analysis intact.

## D-003 — Single-worker benchmark
Do not expand concurrency; avoid confounding latency and memory on constrained hardware.

## D-004 — VLM-only claims unverified
No VLM-only claim becomes VERIFIED solely because it is syntactically valid, fluent, repeated or model-confident.

## D-005 — Real integration evidence required
Mocks can test plumbing but cannot prove real model claims reach EvidenceFusion.

For new decisions record ID, context, options, decision, evidence, consequences, date and commit.
