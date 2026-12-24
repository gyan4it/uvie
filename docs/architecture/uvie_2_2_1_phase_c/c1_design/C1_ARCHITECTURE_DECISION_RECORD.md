# C1 — Architecture Decision Record

**Document:** UVIE 2.2.1 Phase C1 — Orchestrator Wiring Design Review  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## Decisions requiring approval

### ADR-01: Orchestrator as canonical entry point

**Decision:** `DefaultVisualReasoningOrchestrator.reason()` is the single canonical orchestration entry point. All transports (MCP, REST, CLI) call it.

**Alternatives:**
- A: Keep separate paths (MCP inline, REST direct) — rejected (duplicates logic, inconsistent output).
- B: Create new orchestrator from scratch — rejected (existing orchestrator works, just needs wiring).

**Trade-offs:** Requires moving `_run_unified_pipeline` body into orchestrator. Medium effort, high value.

### ADR-02: Fallback when orchestrator is None

**Decision:** Transport adapters fall back to current behavior if orchestrator is None. This enables gradual migration and test compatibility.

**Alternatives:**
- A: Require orchestrator (fail if None) — rejected (breaks existing tests).
- B: Fall back to current path — accepted (backward compat).

**Trade-offs:** Temporary dual path. Removed after migration complete.

### ADR-03: REST error handling

**Decision:** Catch all exception types (ModelNotConfiguredError, AdapterUnavailableError, MediaValidationError, PathSecurityError, ValueError, FileNotFoundError, ValidationError, other). Map to appropriate HTTP status codes.

**Alternatives:**
- A: Catch only MediaValidationError and PathSecurityError (current) — rejected (unhandled exceptions → 500).
- B: Catch all — accepted (proper error mapping).

**Trade-offs:** More code in routes.py. Better UX.

### ADR-04: VIRL wiring scope

**Decision:** Wire VIRL into orchestrator's VLM inference path. Call `VIRL.process_response()` on adapter output. Use `to_fusion_claims()` for fusion.

**Alternatives:**
- A: Wire only claim extraction — rejected (loses terminal outcome classification).
- B: Wire full VIRL — accepted (response validation + claim extraction + validation).

**Trade-offs:** VIRL is lightweight (schema validation). No significant latency impact.

### ADR-05: PDF extraction scope

**Decision:** Extract `_handle_analyze_pdf` into a new `PdfAnalysisService` (application layer). Decompose into smaller functions.

**Alternatives:**
- A: Keep in tools.py — rejected (business logic in transport).
- B: Extract to application service — accepted (consistent with architecture).

**Trade-offs:** Medium effort. Requires careful decomposition to preserve behavior.

### ADR-06: Provenance capture scope

**Decision:** Populate Provenance fields in all services (image, document, layout, color, video). Create EvidenceEnvelope in orchestrator output.

**Alternatives:**
- A: Populate only in orchestrator — rejected (services have the data).
- B: Populate in each service — accepted (services know their engine/method).

**Trade-offs:** Minor code changes in 5 services. No new dependencies.

### ADR-07: REST endpoint parity

**Decision:** Add `/v1/perceive` and `/v1/analyze/visual_question` endpoints. Do NOT add compare, audit, tile, analyze_pdf to REST unless demonstrated need.

**Alternatives:**
- A: Full parity (all 11 MCP tools) — rejected (complex endpoints not needed for REST).
- B: Minimal parity (perceive + visual_question) — accepted (most useful for REST clients).

**Trade-offs:** REST remains a subset of MCP. Consistent with Phase B review finding.

---

## Deferred decisions

| Decision | Reason | Deferred to |
|---|---|---|
| Remove `_run_unified_pipeline` entirely | Need orchestrator wired first | Phase C (after C1) |
| Remove `_FakeTaskRouter` | Need PolicyTaskRouter wired | C1.2 |
| Make EvidenceEnvelope canonical transport | Phase B decision: cross-subsystem only | Phase C+ |
| Change Finding.finding_id to str | Phase B review: keep UUID | Not planned |
| Add semantic/temporal conflicts | Requires color/timestamp data | Phase C+ |
| Wire VIRL into production | Requires orchestrator wiring first | C1.3 |

---

*Document: C1_ARCHITECTURE_DECISION_RECORD.md*  
*See C1_DESIGN_REVIEW_REPORT.md for findings and readiness.*