# 06 — Evidence Validation Rules

**Document:** UVIE 2.2.1 Phase B — Evidence and Provenance Architecture  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## 1. Validation Rules

### 1.1 Evidence identity

| Rule | Severity | Description |
|---|---|---|
| EID-001 | ERROR | `evidence_id` must be non-empty string. |
| EID-002 | ERROR | `evidence_id` must be valid UUID4 format (if UUID-based). |
| EID-003 | WARNING | `asset_ref` should be non-null for document evidence. |
| EID-004 | WARNING | `parent_evidence_ids` must not contain the evidence's own ID (no self-reference). |
| EID-005 | ERROR | `parent_evidence_ids` must not form a cycle. |

### 1.2 Source attribution

| Rule | Severity | Description |
|---|---|---|
| SRC-001 | ERROR | `source` must be a valid `SourceType` enum value. |
| SRC-002 | WARNING | `source` must not be `UNKNOWN` for CV/OCR findings (they have known sources). |
| SRC-003 | INFO | `UNKNOWN` source is acceptable for imported or legacy evidence. |

### 1.3 Confidence

| Rule | Severity | Description |
|---|---|---|
| CONF-001 | ERROR | Confidence value must be in [0.0, 1.0] if provided. |
| CONF-002 | WARNING | Confidence must not be 1.0 for model-inferred claims (overconfidence). |
| CONF-003 | INFO | Confidence may be None for deterministic measurements. |

### 1.4 Timestamps

| Rule | Severity | Description |
|---|---|---|
| TS-001 | ERROR | Timestamp must be valid ISO 8601 if provided. |
| TS-002 | WARNING | Timestamp must not be in the future. |
| TS-003 | INFO | Missing timestamp defaults to current time (not fabricated). |

### 1.5 Coordinate systems

| Rule | Severity | Description |
|---|---|---|
| COORD-001 | ERROR | If `bbox` is provided, `space` must be a valid `CoordinateSpace`. |
| COORD-002 | WARNING | If `space` is NORMALISED, `source_width` and `source_height` must be provided. |
| COORD-003 | INFO | CROP_RELATIVE space requires a parent region reference. |

### 1.6 Provenance completeness

| Rule | Severity | Description |
|---|---|---|
| PROV-001 | WARNING | `engine` should not be "unknown" for DETECTED tier evidence. |
| PROV-002 | INFO | `model_id` is None for non-VLM sources (expected). |
| PROV-003 | WARNING | `source_hash` should be provided for reproducibility. |

### 1.7 Invalid/incomplete/partial evidence

- **Invalid evidence:** Fails ERROR-level rules. Not included in fusion. Logged with error code.
- **Incomplete evidence:** Fails WARNING-level rules. Included in fusion with warnings. Marked as `UNVERIFIED`.
- **Partial evidence:** Some fields present, others missing. Accepted with INFO-level warnings. Marked as `PARTIAL` (new Status value from Phase A).

---

## 2. Affected Files

| File | Change |
|---|---|
| `src/uvie/domain/perception.py` | Add `EvidenceValidator` class. |
| `src/uvie/application/evidence_fusion.py` | Call validator before fusion. |

---

## 3. Acceptance Criteria

1. `EvidenceValidator.validate(evidence)` returns list of rule violations.
2. ERROR-level violations exclude evidence from fusion.
3. WARNING-level violations include evidence with warnings.
4. All existing tests pass.

---

## 4. Risks and Trade-offs

| Risk | Mitigation |
|---|---|
| Over-validation rejects valid evidence | WARNING/INFO levels are advisory, not blocking. |
| Validation adds overhead | Validation is lightweight (field checks only). |

---

*Document 06 of 11. See `07_EVIDENCE_FUSION_INTEGRATION_PLAN.md` for fusion integration.*
