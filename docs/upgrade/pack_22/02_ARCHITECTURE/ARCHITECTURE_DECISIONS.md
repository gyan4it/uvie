# UVIE 2.2 Architecture Decisions

## ADR-2.2-001 — Preserve UVIE 2.0
**Decision:** Incremental upgrade only. Preserve deterministic modules, public interfaces and passing tests.

## ADR-2.2-002 — Qwen2.5-VL 3B remains the only configured VLM
**Decision:** Use existing local Ollama `qwen2.5vl:3b`. No model download, replacement or cloud inference in this programme.

## ADR-2.2-003 — Add Vision Inference Reliability Layer
**Decision:** Insert a reliability/normalization boundary between model adapter and EvidenceFusion.

## ADR-2.2-004 — Empty response is failure, not empty analysis
**Decision:** `None`, empty, whitespace-only, truncated and malformed outputs have explicit failure outcomes.

## ADR-2.2-005 — Structured claims are mandatory for fusion
**Decision:** Free-text summaries may be retained but cannot count as structured findings/evidence.

## ADR-2.2-006 — VLM-only claims are unverified
**Decision:** Model inference is advisory. Verification requires claim-specific independent evidence or human review.

## ADR-2.2-007 — Sequential resource constraint retained
**Decision:** One VLM request at a time. No concurrency or distributed queue expansion.

## ADR-2.2-008 — Deferred scope remains deferred
**Decision:** Video, scanner hardware validation, full-resolution inference, broad preprocessing automation and unrelated staging integration remain outside this assignment.

## ADR-2.2-009 — Performance claims require measurement
**Decision:** No assumed GPU speedup. Measure actual runtime, process memory and system conditions.
