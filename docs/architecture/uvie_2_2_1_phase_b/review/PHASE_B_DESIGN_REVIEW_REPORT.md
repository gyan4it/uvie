# Phase B Design Review Report

**Document:** UVIE 2.2.1 Phase B — Independent Architecture Review  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`  
**Branch:** `feature/p15-security-release`  
**HEAD:** `77f57cd7ad4359adb3761015608520e566f14b51`  
**Phase A status:** PASS WITH LIMITATIONS (closure audit complete)  
**Review type:** Independent technical review (documentation-only, no source changes).

---

## 1. Executive summary

The 11 Phase B planning documents are comprehensive and well-structured. However, the independent review identified **5 conditions** that must be resolved before implementation, **2 reclassifications** of proposed changes, and **1 unsupported assumption** that must be corrected.

**Overall recommendation: APPROVE WITH CONDITIONS.**

The most significant finding is that the proposed `Finding.finding_id: UUID → str` change (Stage B1) is **not necessary** and should be replaced with a less disruptive approach (keep UUID internally, convert at serialization boundaries). This avoids breaking 15+ test files and the REST API schema.

---

## 2. Findings by architectural question

### A. Evidence identity (UUID → str)

**Finding:** The Phase B plan proposes changing `Finding.finding_id` from `UUID` to `str`. This is NOT necessary.

**Evidence:**
- `Finding.finding_id` is `UUID` (models.py:55). `Claim.claim_id` is `str` (perception.py:86). Conversion uses `str()` and `UUID()` with fallback.
- The conversion loss only occurs for non-UUID `claim_id` strings (edge case). For all normal UUID-based IDs, round-trip is lossless.
- Changing to str would require updating: `schemas.py` (FindingOut.finding_id: UUID), `test_domain_models.py`, `test_schemas.py`, `test_phase_a_contracts.py` (15+ call sites), and all API serialization.
- The `to_perception_result()` adapter already converts `str(f.finding_id)` for Region.region_id.

**Recommendation:** Keep UUID internally. Convert at serialization boundaries (already done). Add a `str_id` property if needed. Do NOT change the domain type.

**Severity:** P1 (proposed change is unnecessary and disruptive).

### B. EvidenceEnvelope integration

**Finding:** EvidenceEnvelope is defined but not consumed. The Phase B plan does not specify where it should be created.

**Recommendation:**
- **Owner:** `VisualReasoningOrchestrator` (application layer).
- **Creation point:** After evidence fusion, before returning the perception result.
- **Flow:** Orchestrator → fuse() → create EvidenceEnvelopes from fused evidence → attach to PerceptionResult (new field: `evidence_envelopes: list[EvidenceEnvelope]`).
- **Do NOT** make EvidenceEnvelope the canonical transport contract. It is a cross-subsystem exchange format. Keep AnalysisResult/PerceptionResult as the primary contracts.

**Severity:** P2 (design gap, not a defect).

### C. EvidenceFusion integration

**Finding:** The Phase B plan says "wire VIRL into fusion" but does not specify the exact integration point.

**Recommendation:**
- **One canonical fusion pathway:** `VisualReasoningOrchestrator.reason()` calls `EvidenceFusion.fuse()` after collecting CV/OCR/VLM outputs.
- **MCP tools:** `_run_unified_pipeline()` should call the orchestrator (Phase C), not fusion directly.
- **REST:** `analyze_image` should call the orchestrator (Phase C), not `ImageAnalysisService` directly.
- **Services that should call the orchestrator:** MCP, REST, CLI (via perceive command).
- **Services that should remain simple adapters:** ColorAnalysisService, DocumentAnalysisService, LayoutAnalysisService, VideoAnalysisService (called by orchestrator).

**Severity:** P1 (architectural clarity needed).

### D. CacheManager security

**Finding:** The reported path traversal risk is **theoretical, not reproducible** in normal usage.

**Evidence:**
- `CacheManager._path(key)` uses `self.cache_dir / f"{key}.json"`.
- In production, `key` always comes from `fingerprint()` which returns `hashlib.sha256(...).hexdigest()` (64 hex chars).
- The risk exists only if an attacker calls `cache.get(arbitrary_key)` or `cache.put(arbitrary_key, value)` directly.
- No production code path passes attacker-controlled keys.

**Classification:** LOW (code fragility, not exploitable vulnerability).

**Recommended fix:** Sanitize key in `_path()`: validate that key matches `^[a-f0-9]{64}$` or use `os.path.basename()`. Add regression test.

**Severity:** P2 (defensive hardening, not a vulnerability).

### E. JobQueue reliability

**Finding:** JobQueue has real bugs (duplicate failures on retry, in-memory cancel, ignored max_workers). However, these are **reliability issues**, not evidence/provenance issues.

**Recommendation:** Move JobQueue fixes to a separately scoped reliability phase (Phase E from the original roadmap). Do NOT include in Phase B. Phase B should focus on evidence identity, provenance, and fusion.

**Severity:** P2 (belongs in a different phase).

### F. Provenance architecture

**Finding:** Provenance (domain dataclass) and ProvenanceRecord (envelope Pydantic) serve different serialization needs. `Provenance.from_evidence()` is a conversion helper, not composition.

**Recommendation:**
- **Provenance (domain):** Authoritative source of lineage for domain models. Frozen dataclass.
- **ProvenanceRecord (envelope):** Pydantic model for cross-subsystem exchange. Typed replacement for `provenance: dict[str, Any]`.
- **Authoritative source:** Domain `Provenance` is authoritative. `ProvenanceRecord` is derived from it.
- **Conversion:** `ProvenanceRecord.from_provenance(prov: Provenance)` factory. Not the reverse.
- **Do NOT** claim composition. They are separate types with a conversion function.

**Severity:** P1 (clarity needed, but not a defect).

### G. Conversion diagnostics

**Finding:** The Phase B plan proposes `ConversionResult` with preserved/transformed/omitted fields, warnings, errors, diagnostics.

**Recommendation:** Must preserve:
- Source and destination object identity (IDs).
- Warnings and omissions (human-readable).
- Original values (for audit trail).
- Conversion errors (fatal).
- Schema version (for migration).

Existing conversion APIs (`finding_to_claim()`, `claim_to_finding()`) must remain usable without diagnostics. New `*_with_diagnostics()` functions are additive.

**Severity:** P2 (design, not a defect).

### H. Evidence relationships

**Finding:** 6 relationship types proposed. Directionality and cardinality not specified.

**Recommendation:**
- **Directionality:** All relationships are directed (source → target).
- **Cardinality:** One-to-many (one source can relate to many targets).
- **Identity:** Relationships reference evidence IDs (str).
- **Location:** Relationships belong in `PerceptionGraph` (already has `GraphEdge`). Domain-level `EvidenceRelation` is optional (add if needed for serialization).
- **Validation:** No self-references. No cycles for DERIVED_FROM (DAG). Other types allow cycles.

**Severity:** P2 (design, not a defect).

---

## 3. Resource and security review

### 3.1 Resource constraints

| Constraint | Proposed architecture impact | Assessment |
|---|---|---|
| Windows 11, i3-1115G4 (2c/4t) | Sequential execution by default. Single VLM worker. | OK |
| 8 GB RAM | Evidence records are frozen dataclasses (immutable, cacheable). No heavyweight deps. | OK |
| CPU-only inference | No GPU acceleration. VLM cold start 67-106s. | OK |
| Local Ollama, Qwen2.5-VL 3B | Model stays resident. No cloud. | OK |
| No paid APIs | All local. | OK |

**No heavyweight dependencies proposed.** All Phase B types use stdlib (dataclasses, uuid, datetime, enum) + existing pydantic. OK.

### 3.2 Security risks

| Risk | Source | Severity | Mitigation |
|---|---|---|---|
| Cache key path traversal | `cache.py:_path()` uses key directly as filename | LOW (not exploitable in production) | Sanitize key (validate hex format) |
| Untrusted model output | VLM returns free text, parsed as claims | MEDIUM (prompt injection) | Sanitize in `_sanitize_for_prompt()` (already exists). Schema validation via ModelOutput. |
| File path validation | `resolve_allowed_path()` default-deny | LOW (well-implemented) | No change needed. |
| Temp file cleanup | `finally` block in PDF handler | LOW (crash recovery gap) | Add startup sweep (Phase E). |
| Serialization of untrusted data | `json.dumps(default=str)` in cache | LOW (str fallback is safe) | No change needed. |

---

## 4. Conditions for approval

1. **Stage B1 must NOT change `Finding.finding_id` from UUID to str.** Keep UUID internally, convert at serialization boundaries. This avoids breaking 15+ test files and schemas.
2. **EvidenceEnvelope must NOT become the canonical transport contract.** It is a cross-subsystem exchange format. AnalysisResult/PerceptionResult remain primary.
3. **JobQueue fixes must be moved to a separate reliability phase.** They are not evidence/provenance concerns.
4. **CacheManager path sanitization must be added as a defensive fix** (not a Phase B requirement, but should be done).
5. **Provenance.from_evidence() must NOT claim composition.** It is a conversion helper with limited data.

---

## 5. Recommended first implementation stage

**Stage B1: Evidence Identity** (revised scope, 2-3 days).

Revised scope (excluding UUID→str change):
1. Add `parent_evidence_ids: list[str]` field to `Finding`, `Claim`, `Region`, `TextBlock`, `Measurement` (additive, with default).
2. Add `str_id` property to `Finding` and `Evidence` that returns `str(finding_id)` / `str(evidence_id)` for serialization.
3. Update `perception_adapter.py` to populate `parent_evidence_ids` during conversion.
4. Add tests for identity stability and parent-child relationships.

Do NOT change `finding_id` type from UUID to str.

---

*Document: PHASE_B_DESIGN_REVIEW_REPORT.md*  
*See PHASE_B_DECISION_REGISTER.md for decision details.*
