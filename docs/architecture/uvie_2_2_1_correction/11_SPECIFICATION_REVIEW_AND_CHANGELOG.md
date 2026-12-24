# 11 — Specification Review and Changelog

**Document:** UVIE 2.2.1 Engineering Correction Specification  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`  
**Commit:** `77f57cd7ad4359adb3761015608520e566f14b51`  
**Review type:** Independent technical review and architectural correction pass.

---

## 1. Findings from the Independent Review

### 1.1 Verified code facts

| Claim in original spec | Verified against code | Result |
|---|---|---|
| "OllamaAdapter creates a new httpx.Client per call" (DEF-023) | `OllamaAdapter.__init__` (ollama_adapter.py:39) creates `self._client = httpx.Client(...)` and stores it. `analyze_image`, `health_check`, `_model_digest` all reuse `self._client`. `close()` closes it. | **NOT REPRODUCIBLE.** DEF-023 removed. |
| "atexit cleanup handler needed" (DEF-008) | `_handle_analyze_pdf` has a `finally` block (tools.py:1530) that cleans up temp files. No `atexit` handler exists. `atexit` does NOT handle SIGKILL/SIGTERM. | **Corrected.** Removed atexit claim. Use `TemporaryDirectory` + startup sweep. |
| "Claim = Finding alias is safe" (04, Section 2.2) | `Finding` constructor: `finding_id: UUID, category, label, description, source_type: SourceType, confidence, evidence_refs: list[UUID], attributes`. `Claim` constructor: `claim_id: str, statement, source: str, status: EvidenceStatus, confidence, confidence_basis, evidence_refs: list[str]`. | **NOT SAFE.** Direct alias would break all call sites. Replaced with explicit conversion functions. |
| "REST only catches MediaValidationError and PathSecurityError" | `routes.py:154,163,172,181,192` — all 5 handlers catch only `(MediaValidationError, PathSecurityError)`. | **Confirmed.** `ModelNotConfiguredError` and `AdapterUnavailableError` propagate unhandled → 500. |
| "httpx.Client is already persistent" | Verified (see above). | **Confirmed.** DEF-023 removed. |
| "MCP _map_exception isinstance checks never match ollama classes" | `tools.py:424-427` checks `isinstance(exc, ImageAnalysisService.AdapterUnavailableError)` but ollama raises `ollama_adapter.AdapterUnavailableError` (different class). `.code` branch (line 414) catches first. | **Confirmed.** Error mapping works via `.code` but `retryable` defaults to `False`. |
| "VisualReasoningOrchestrator never instantiated" | `server.py:83-187` — no reference to VisualReasoningOrchestrator. | **Confirmed.** |
| "VIRL is test-only" | `grep` for `VIRL`/`VisionInferenceReliabilityLayer` in `src/` returns no matches. | **Confirmed.** |
| "LayoutAnalysisService not wired in build_default_server" | `server.py:143` creates `ColorAnalysisService`, `DocumentAnalysisService`, but no `LayoutAnalysisService`. | **Confirmed.** |

### 1.2 Contradictions found and corrected

| Contradiction | Location | Correction |
|---|---|---|
| "Claim = Finding alias" vs incompatible constructors | 04, Section 2.2 | Replaced alias with explicit `finding_to_claim()` and `claim_to_finding()` conversion functions. |
| "Evidence and Provenance should be merged" vs separation of concerns | 04, Section 2.3 | Changed to composition: Evidence and Provenance remain separate. EvidenceEnvelope composes both. |
| "atexit handles crash cleanup" vs atexit limitations | 05, DEF-008 | Removed atexit claim. Use `TemporaryDirectory` + startup sweep. |
| "Full REST parity required" vs use-case-based endpoints | 03, Section 4.2 | Changed to: shared orchestration required, endpoint parity recommended based on use cases. |
| "VIRL validates claims" vs VIRL only classifies responses | 04, Section 4.5 | Clarified: VIRL classifies transport/parsing outcomes, not semantic correctness. |
| "Ollama has no connection pooling" vs persistent client | 05, DEF-023 | Removed DEF-023 (not reproducible). |
| Severity classifications too aggressive | 05, all defects | Reclassified: DEF-004–008 P0→P1, DEF-012/013/018 P1→P2. |

---

## 2. Changed Architectural Decisions

### 2.1 Claim/Finding (CORRECTED)

**Original:** `Claim = Finding` alias (direct alias, no conversion).

**Corrected:** Keep `Finding` and `Claim` as separate types. Add explicit conversion functions in `perception_adapter.py`:
- `finding_to_claim(finding: Finding) -> Claim`
- `claim_to_finding(claim: Claim) -> Finding`

**Rationale:** Constructor signatures are incompatible (UUID vs str IDs, different field names). Direct alias would break all existing call sites. Explicit conversion is testable and preserves backward compatibility.

### 2.2 Evidence/Provenance (CORRECTED)

**Original:** Merge provenance fields into `Evidence`. `Provenance.from_evidence()` factory.

**Corrected:** Keep `Evidence` and `Provenance` as separate types. `Evidence` remains a data record. `Provenance` remains lineage metadata. `EvidenceEnvelope` (Phase 3) composes both. `Provenance.from_evidence()` creates provenance from an evidence record.

**Rationale:** Separation of concerns. Evidence is what was measured; Provenance is how it was measured. Merging would conflate data with lineage.

### 2.3 VIRL (CORRECTED)

**Original:** "VIRL validates claims."

**Corrected:** VIRL performs four distinct functions:
1. **Response validation** (transport/model): timeout, transport error, empty response, malformed JSON → 10 terminal outcomes.
2. **Claim extraction** (syntactic): parse VLM output into Claim objects. Parsing success ≠ factual correctness.
3. **Evidence-support assessment** (correlation): does the claim match OCR/CV evidence? → cross_validated or unverified.
4. **Semantic verification** (human/external): is the claim factually correct? VIRL does NOT do this.

**Rationale:** The original spec equated parsing success with verification, which is incorrect. `model_inferred` claims are NEVER automatically upgraded to `verified`.

### 2.4 PDF temporary files (CORRECTED)

**Original:** "Add atexit cleanup handler."

**Corrected:** Use `tempfile.TemporaryDirectory()` context manager (auto-cleanup on normal exit). Add startup sweep of `uvie_pdf_pages/` for crash recovery. The existing `finally` block (tools.py:1530) handles normal exceptions. `atexit` does NOT handle SIGKILL/SIGTERM — do not rely on it.

### 2.5 REST parity (CORRECTED)

**Original:** "Align REST to MCP capabilities. Add 6 new REST endpoints."

**Corrected:** Shared orchestration is required (both use `VisualReasoningOrchestrator`). Endpoint parity is recommended based on use cases: add `/v1/perceive` and `/v1/analyze/visual_question`. Do not add compare, audit, tile, analyze_pdf unless demonstrated need. Fix REST error handling (catch `ModelNotConfiguredError`, `AdapterUnavailableError`).

### 2.6 Concurrency (ADDED)

**Original:** Mentioned global lock but no explicit policy.

**Corrected:** Sequential by default. Single VLM worker. No background queue. Concurrency limits documented in 08_RESOURCE_AND_PERFORMANCE_POLICY.md Section 4. Consider per-resource locks as Phase C optimization.

---

## 3. Defects Removed or Reclassified

### 3.1 Removed

| ID | Reason |
|---|---|
| DEF-023 | Not reproducible. `httpx.Client` is already persistent (created in `__init__`, reused across calls, closed in `close()`). |

### 3.2 Reclassified

| ID | Original | New | Reason |
|---|---|---|---|
| DEF-004 | P0 | P1 | BBox alias is safe (identical fields). No functional impact. |
| DEF-005 | P0 | P1 | No data loss. Conversion needed, not blocking. |
| DEF-006 | P0 | P1 | Composition approach. No data loss. |
| DEF-007 | P0 | P1 | Works correctly. Architectural impurity, not correctness. |
| DEF-008 | P0 | P1 | `finally` block exists. Crash is edge case. |
| DEF-012 | P1 | P2 | Asset_id lost but no functional impact. |
| DEF-013 | P1 | P2 | Logging issue, not data integrity. |
| DEF-018 | P1 | P2 | Maintainability, not correctness. |

### 3.3 Status markers

All 25 active defects now have status markers: CONFIRMED (22), RECLASSIFIED (8), REMOVED (1), NOT REPRODUCIBLE (1). No defect is marked NOT REPRODUCIBLE except DEF-023.

---

## 4. Backward Compatibility Corrections

| Correction | Impact |
|---|---|
| BBox alias: verified safe (identical constructor signatures) | No risk. Alias is transparent. |
| Claim/Finding: no alias, explicit conversion functions | Lower risk than alias. All call sites unchanged. |
| Evidence/Provenance: composition, not merge | No type changes. EvidenceEnvelope already composes. |
| Status enum: add 6 values | Additive. Existing values unchanged. |
| PerceptionResult.status: str → Status | Serialization updated in `to_dict()`. Backward-compatible (`.value` produces same string). |

---

## 5. Unresolved Decisions

| # | Question | Recommendation |
|---|---|---|
| 1 | Should `Claim` and `Finding` be fully merged or kept separate? | Keep separate (lower risk, explicit conversion). |
| 2 | Should `PerceptionResult` replace `AnalysisResult`? | Coexist (additive). Remove in 3.0.0. |
| 3 | Should VIRL be wired into every VLM call? | Yes (evidence integrity is non-negotiable). |
| 4 | Should the global lock be replaced with a queue? | Keep lock (single-user, CPU-only). Revisit if multi-user. |
| 5 | Should REST gain all MCP tools? | Shared orchestration required. Endpoint parity: add perceive + visual_question only. |
| 6 | Should `DefaultTaskRouter` be deleted? | Deprecate (tests may reference it). |

---

## 6. Final Implementation Authorization Recommendation

**The specification is ready for implementation, starting with Phase A (Domain Contracts).**

Conditions:
1. Phase A changes are additive only (new enum values, alias, conversion functions). No behavior change.
2. Phase B consolidates routers and fixes cache. Medium risk.
3. Phase C extracts the unified pipeline. High risk — requires careful testing.
4. Phase D wires VIRL and evidence integrity. Medium risk.
5. Phase E fixes cleanup and errors. Low risk.
6. Phase F verifies everything. No code changes.

**Authorization:** Proceed with Phase A. Do not begin Phase B until Phase A exit criteria are met.

---

## 7. Changes Made to Each Specification Document

| Document | Changes |
|---|---|
| `01_BASELINE_AND_AUDIT_VERIFICATION.md` | Added reclassification note. Marked DEF-023 as REMOVED. |
| `02_CURRENT_ARCHITECTURE_AND_DEPENDENCY_MAP.md` | No changes (accurate as-is). |
| `03_TARGET_ARCHITECTURE.md` | Added Section 4.2 (REST parity corrected). Added concurrency reference. |
| `04_CANONICAL_DOMAIN_CONTRACTS.md` | Section 1.2: added compatibility proof for BBox alias. Section 2.2: replaced alias with explicit conversion functions. Section 2.3: changed merge to composition. Section 4.5: clarified VIRL four concerns. |
| `05_DEFECT_CORRECTION_REGISTER.md` | Reclassified 8 defects. Removed DEF-023. Updated summary table. Added status markers. Corrected DEF-008 atexit claim. |
| `06_IMPLEMENTATION_ROADMAP.md` | No changes (phases still valid). |
| `07_TESTING_AND_ACCEPTANCE_PLAN.md` | No changes (test plan still valid). |
| `08_RESOURCE_AND_PERFORMANCE_POLICY.md` | Section 4: replaced with explicit concurrency policy. |
| `09_MIGRATION_AND_BACKWARD_COMPATIBILITY.md` | Updated Claim/Finding replacement (conversion, not alias). |
| `10_FINAL_ENGINEERING_DECISION.md` | Updated defect counts (P0=3, P1=12, P2=11, Removed=1). |
| `11_SPECIFICATION_REVIEW_AND_CHANGELOG.md` | **New document** (this file). |

---

## 8. Confirmation

- **No source code was modified during this review.**
- **No tests were modified.**
- **No dependencies were installed.**
- **No Git branch or commit was changed.**
- **HEAD remains `77f57cd7ad4359adb3761015608520e566f14b51`.**
- **Git working tree:** 0 modified, 0 deleted, 11 untracked (10 spec docs + this changelog).

---

*Document 11 of 11. Specification review complete. Implementation may begin with Phase A.*
