# 07 — Evidence Fusion Integration Plan

**Document:** UVIE 2.2.1 Phase B — Evidence and Provenance Architecture  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## 1. Current EvidenceFusion

`EvidenceFusion.fuse(cv_measurements, ocr_blocks, vlm_claims, vlm_summary)`:
- Classifies inputs into measured/ocr_detected/model_inferred.
- Conflict detection: numeric count mismatch (regex on VLM summary).
- Cross-validation: substring matching (VLM claim in OCR text).
- Returns `FusedEvidence` with 6 buckets.

### 1.1 Gaps

1. No spatial information in fusion (regions, bboxes).
2. No confidence comparison (confidence values ignored).
3. No typed evidence (dicts, not structured).
4. Conflict detection is simplistic (numeric only).
5. No evidence relationships (SUPPORTS, CONTRADICTS).
6. No VIRL integration (claim validation not wired).
7. No validation before fusion.

---

## 2. Proposed Fusion Evolution

### 2.1 Input types

Replace `list[dict[str, Any]]` with typed evidence:

```python
def fuse(
    self,
    *,
    cv_measurements: list[Measurement] | None = None,
    ocr_blocks: list[TextBlock] | None = None,
    vlm_claims: list[Claim] | None = None,
    vlm_summary: str | None = None,
    relationships: list[EvidenceRelation] | None = None,
) -> FusedEvidence:
```

### 2.2 Enhanced conflict detection

- **Numeric conflicts:** VLM states count N, OCR finds M → CONTRADICTS.
- **Spatial conflicts:** VLM claims object in region X, CV finds no object → CONTRADICTS.
- **Semantic conflicts:** VLM says "red", color analysis says "blue" → CONTRADICTS.

### 2.3 Confidence handling

- VLM confidence is model-inferred (not comparable to CV confidence).
- Cross-validation upgrades confidence (OCR support increases VLM claim confidence).
- Conflicts reduce confidence (contradiction lowers both).

### 2.4 VIRL integration

Wire VIRL into fusion pipeline:
1. VLM response → VIRL.process_response() → InferenceResult with outcome.
2. InferenceResult.claims → ClaimExtractor → Claim objects.
3. Claims → EvidenceFusion.fuse() as vlm_claims.
4. Fusion uses VIRL terminal outcome to set verification status.

### 2.5 Evidence relationships in fusion

- VLM claim supported by OCR text → `SUPPORTS` relationship.
- VLM claim contradicted by CV measurement → `CONTRADICTS` relationship.
- Claim derived from CV region → `DERIVED_FROM` relationship.

---

## 3. Do Not Assume Semantic Correctness

- Multiple systems agreeing does NOT prove correctness.
- VLM claims remain `model_inferred` even if OCR matches.
- Cross-validation upgrades to `cross_validated` only if independently verified.
- Conflicts are surfaced, not silently resolved.

---

## 4. Affected Files

| File | Change |
|---|---|
| `src/uvie/application/evidence_fusion.py` | Accept typed inputs. Enhanced conflict detection. |
| `src/uvie/application/virl.py` | Wire into fusion pipeline. |
| `src/uvie/application/visual_reasoning_service.py` | Use fusion in orchestrator. |
| `src/uvie/adapters/mcp/tools.py` | Use typed fusion in unified pipeline. |

---

## 5. Acceptance Criteria

1. `fuse()` accepts typed inputs (Measurement, TextBlock, Claim).
2. Spatial conflicts detected.
3. VIRL terminal outcome used in fusion.
4. All existing tests pass.

---

## 6. Risks and Trade-offs

| Risk | Mitigation |
|---|---|
| Typed inputs break existing callers | Keep dict-based overloads for backward compat. |
| Enhanced conflict detection may produce false positives | Start with numeric + spatial, add semantic later. |

---

*Document 07 of 11. See `08_BACKWARD_COMPATIBILITY_AND_MIGRATION.md` for migration.*
