# AGENTS.md — UVIE 2.2.1

## Mission
Execute the Semantic Vision Capability Recovery release: audit the actual inference path, benchmark the installed local VLM, validate claims and prove or disprove real VLM-to-EvidenceFusion integration.

## Authority
The checked-out repository, tests, runtime configuration and reproducible measurements are the implementation source of truth. This package defines scope and acceptance, not existing implementation facts. Record discrepancies rather than silently assuming.

## Hard constraints
- Preserve the UVIE 2.2 deterministic PDF/OCR/OpenCV baseline.
- Use only the currently configured `qwen2.5vl:3b` through Ollama.
- Do not download, replace or add models; no cloud or paid APIs.
- No video, distributed processing, multi-worker VLM inference or unrelated UI/API redesign.
- Do not weaken validation, security or tests.
- Keep single-worker inference.
- Do not log secrets, private documents or unredacted personal data.
- Do not commit model binaries, credentials or private benchmark assets.

## Autonomous execution
Execute all safe phases without routine approval. Ask only for genuinely blocking user decisions. At each phase: inspect, form a testable hypothesis, make the smallest justified change, run focused and regression tests, record commands/results/evidence/commit, then continue. Preserve existing user changes.

## Engineering rules
- Follow current architecture and conventions.
- Separate transport success, response parsing and semantic correctness.
- Empty response is not a successful no-findings result.
- Preserve bounded raw response diagnostics where privacy permits.
- Validate schemas and field limits; record rejected claims and reasons.
- Keep provenance for every claim.
- VLM-only claims remain `MODEL_INFERRED` / `UNVERIFIED`.
- Mocks test plumbing but do not prove real-model integration.

## Final output
Complete `FINAL_VALIDATION_REPORT_TEMPLATE.md`, update trackers and risks, report exact Git status/commits and commands actually run. Decide PASS, PASS WITH LIMITATIONS or NOT READY. Never claim unrun tests or unobserved capabilities.
