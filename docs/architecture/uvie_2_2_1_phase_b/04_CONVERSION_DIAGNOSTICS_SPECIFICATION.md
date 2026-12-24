# 04 — Conversion Diagnostics Specification

**Document:** UVIE 2.2.1 Phase B — Evidence and Provenance Architecture  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## 1. Current Conversion Behavior

### 1.1 finding_to_claim()

- Preserves: statement, source, confidence, evidence_refs, attributes.
- Transforms: finding_id (UUID→str), source_type (SourceType→str), status (derived from source).
- Omits: category, label (stored in attributes, not top-level Claim fields).
- Losses: finding_id reversibility (if non-UUID), source_type enum (converted to str).

### 1.2 claim_to_finding()

- Preserves: statement→description, source→source_type (best effort), confidence, evidence_refs (valid UUIDs only), attributes.
- Transforms: claim_id (str→UUID if valid, else new), status→attributes, confidence_basis→attributes.
- Omits: invalid evidence_refs (preserved in attributes["invalid_evidence_refs"]), unknown source (preserved in attributes["original_source"]).
- Losses: claim_id (if non-UUID, new UUID generated), source_type (if unknown, SourceType.UNKNOWN).

### 1.3 Provenance.from_evidence()

- Preserves: method.
- Omits: engine, model_id, source_hash, coordinate_space, preprocessing (defaults).
- Loss: all lineage metadata (Evidence doesn't carry it).

### 1.4 EvidenceEnvelope factory methods

- `from_uvie_analysis_result()`: converts AnalysisResult to envelopes. Preserves measurements, findings, evidence. Omits: request_id (if None), timing (if None).
- `from_uvie_inference_result()`: converts InferenceResult to envelopes. Preserves claims, summary, limitations. Omits: raw response (only summary stored).

---

## 2. Proposed Conversion Diagnostics

### 2.1 ConversionResult dataclass

```python
@dataclass(frozen=True)
class ConversionResult:
    """Structured result of a conversion operation."""
    success: bool
    converted: Any  # The converted object
    preserved_fields: list[str]  # Fields preserved without change
    transformed_fields: list[str]  # Fields transformed (type or value change)
    omitted_fields: list[str]  # Fields not carried over
    warnings: list[str]  # Non-fatal issues (e.g., "invalid evidence ref skipped")
    errors: list[str]  # Fatal issues (e.g., "source type unknown")
    diagnostics: dict[str, Any]  # Additional context
```

### 2.2 Conversion functions with diagnostics

```python
def finding_to_claim_with_diagnostics(finding: Finding) -> tuple[Claim, ConversionResult]:
    claim = finding_to_claim(finding)
    result = ConversionResult(
        success=True,
        converted=claim,
        preserved_fields=["statement", "source", "confidence", "evidence_refs", "attributes"],
        transformed_fields=["finding_id→claim_id (UUID→str)", "source_type→source (enum→str)", "status (derived)"],
        omitted_fields=["category", "label (stored in attributes)"],
        warnings=[],
        errors=[],
        diagnostics={"source_type": str(finding.source_type)},
    )
    return claim, result
```

### 2.3 Diagnostic severity

| Level | Meaning | Action |
|---|---|---|
| INFO | Field preserved or transformed normally | Logged |
| WARNING | Field omitted or partially preserved | Logged, surfaced in result |
| ERROR | Conversion failed for this item | Item skipped, error recorded |

### 2.4 Backward compatibility

- Existing `finding_to_claim()` and `claim_to_finding()` remain unchanged (return single object).
- New `*_with_diagnostics()` functions return `(object, ConversionResult)`.
- Callers can choose whether to use diagnostics.

---

## 3. Affected Files

| File | Change |
|---|---|
| `src/uvie/application/perception_adapter.py` | Add `ConversionResult` dataclass and `*_with_diagnostics()` functions. |
| `src/uvie/domain/perception.py` | Add `ConversionResult` to domain (or keep in adapter). |

---

## 4. Acceptance Criteria

1. `ConversionResult` dataclass exists with all fields.
2. `finding_to_claim_with_diagnostics()` returns (Claim, ConversionResult).
3. `claim_to_finding_with_diagnostics()` returns (Finding, ConversionResult).
4. Diagnostics accurately reflect preserved/transformed/omitted fields.
5. Existing `finding_to_claim()` and `claim_to_finding()` unchanged.
6. All existing tests pass.

---

## 5. Risks and Trade-offs

| Risk | Mitigation |
|---|---|
| ConversionResult adds complexity | Optional — callers use simple functions by default. |
| Diagnostics may be inaccurate | Unit tests verify diagnostic accuracy. |

---

*Document 04 of 11. See `05_EVIDENCE_RELATIONSHIP_MODEL.md` for relationship design.*
