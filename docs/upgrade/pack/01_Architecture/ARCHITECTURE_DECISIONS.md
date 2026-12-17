# Architecture Decision Records — UVIE 2.0

Record date, context, decision, alternatives, consequences and status for each change.

## ADR-001 — Hybrid evidence-driven architecture
**Status:** Accepted target direction  
**Decision:** Combine deterministic extraction, CV, OCR, VLM inference, verification and human review.  
**Reason:** Observed model hallucinations and conflicts with measured PDF evidence.  
**Consequence:** More explicit schemas and verification logic; improved traceability.

## ADR-002 — Preserve existing system; evolve incrementally
**Status:** Accepted  
**Decision:** No blanket rewrite. Map target responsibilities onto existing modules and retain interfaces where practical.  
**Consequence:** Repository audit is mandatory before implementation.

## ADR-003 — VLM is replaceable and non-authoritative
**Status:** Accepted  
**Decision:** Keep current Ollama/Qwen2.5-VL 3B adapter if present. Benchmark alternatives; no automatic model replacement. VLM-only assertions cannot be VERIFIED.  
**Consequence:** Semantic inference is advisory until corroborated.

## ADR-004 — Local-first and open-source-first
**Status:** Accepted  
**Decision:** No paid API or cloud inference requirement. Optional network features isolated and disabled by default.  
**Consequence:** Local performance and model footprint must be measured.

## ADR-005 — Claim-specific evidence policies
**Status:** Accepted  
**Decision:** Choose authoritative evidence by claim type, not one global source hierarchy.  
**Consequence:** Verification rules must declare evidence requirements.

## ADR-006 — Human sign-off for subjective print quality
**Status:** Accepted  
**Decision:** Automated output is decision support; final visual/print quality sign-off requires human review.  
**Consequence:** Reports must clearly identify review state.

## ADR-007 — Resource-aware execution
**Status:** Accepted  
**Decision:** Bounded concurrency, one controlled VLM queue by default, adaptive rendering, cache, cleanup and resumability.  
**Consequence:** Throughput may be lower than unbounded parallel execution but predictable on constrained hardware.

## ADR-008 — Separate universal perception from document QA
**Status:** Accepted target direction  
**Decision:** Keep generic perception capabilities separate from document-specific QA rule packs.  
**Consequence:** New domains can reuse core perception without inheriting publishing assumptions.
