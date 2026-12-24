# B2 Provenance Architecture Implementation Report

**Document:** UVIE 2.2.1 Phase B — Stage B2  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`  
**Branch:** `feature/p15-security-release`  
**Baseline HEAD:** `77f57cd7ad4359adb3761015608520e566f14b51`  
**Status:** COMPLETE — all acceptance checks pass.

---

## 1. Final provenance data model

### Domain Provenance (perception.py) — 12 fields

| Field | Type | Default | Description |
|---|---|---|---|
| engine | str | (required) | Producing engine name |
| method | str | (required) | Method used |
| model_id | str \| None | None | Model identifier (VLM only) |
| coordinate_space | CoordinateSpace | PIXEL | Coordinate space of measurements |
| source_hash | str \| None | None | SHA-256 of source content |
| timestamp | datetime | now(UTC) | Creation timestamp |
| preprocessing | list[str] | [] | Preprocessing steps applied |
| parent_evidence_ids | list[str] | [] | Parent evidence IDs (B1) |
| model_digest | str \| None | None | Model digest (B2) |
| adapter | str \| None | None | Adapter name |
| duration_ms | float \| None | None | Processing duration |
| transformation_history | list[str] | [] | Transformation steps applied |

### ProvenanceRecord (evidence_envelope.py) — Pydantic model

12 fields matching domain Provenance, with:
- `coordinate_space: str` (serialized enum value)
- `timestamp: str | None` (ISO 8601 string)
- `from_domain_provenance()` classmethod
- `to_domain_provenance()` method

## 2. ProvenanceRecord schema

- Pydantic BaseModel with `extra="ignore"` (forward compat).
- All fields have defaults (backward compat with older payloads).
- `from_domain_provenance()` converts domain → record (typed, no fabrication).
- `to_domain_provenance()` converts record → domain (with fallback for invalid coordinate_space).

## 3. Conversion contract

| Direction | Function | Losses |
|---|---|---|
| Domain → Record | `ProvenanceRecord.from_domain_provenance(prov)` | datetime→str (ISO), CoordinateSpace→str. No data loss. |
| Record → Domain | `ProvenanceRecord.to_domain_provenance()` | str→CoordinateSpace (fallback to PIXEL on invalid). str→datetime (fallback to now on invalid). |
| Evidence → Provenance | `Provenance.from_evidence(ev)` | Only method and parent_evidence_ids extracted. engine="unknown", model_id=None, source_hash=None (Evidence lacks lineage). Explicitly documented as limited. |

## 4. Actual capture points

| Subsystem | Engine | Method | Model ID | Source hash | Duration | Wired? |
|---|---|---|---|---|---|---|
| CV (OpenCV) | "opencv" | "contour_detection" | None | asset SHA-256 | Yes | Not yet (B6) |
| OCR (Tesseract) | "tesseract" | "adaptive_preprocessing" | None | asset SHA-256 | Yes | Not yet (B6) |
| VLM (Ollama) | "ollama" | "generate" | model_id | asset SHA-256 | Yes | Not yet (B6) |
| PDF (PyMuPDF) | "pymupdf" | "text_extraction" | None | file SHA-256 | Yes | Not yet (B6) |
| Color (Pillow) | "pillow" | "palette_extraction" | None | asset SHA-256 | Yes | Not yet (B6) |
| Video (OpenCV) | "opencv" | "frame_sampling" | None | asset SHA-256 | Yes | Not yet (B6) |

**Deferred integration points (B6):** All capture points are documented but not wired into production code. B2 provides the schema and conversion helpers. B6 will wire provenance capture into the orchestrator and services.

## 5. Files modified

| File | Change |
|---|---|
| `src/uvie/domain/perception.py` | Extended Provenance with 5 new fields: model_digest, adapter, duration_ms, parent_evidence_ids, transformation_history. Updated from_evidence() to carry parent_evidence_ids. |
| `src/uvie/domain/evidence_envelope.py` | Added ProvenanceRecord Pydantic model with from_domain_provenance() and to_domain_provenance(). Added provenance_record field to EvidenceEnvelope (additive, optional). |
| `tests/unit/test_b2_provenance.py` | New file: 18 tests covering Provenance construction, ProvenanceRecord serialization, round-trip conversion, from_evidence, envelope integration, Phase A/B1 regression. |

### Files NOT changed
- No orchestration changes.
- No EvidenceFusion changes.
- No MCP/REST changes.
- No VIRL wiring.

## 6. Test results

| Gate | Result |
|---|---|
| Focused B2 tests | 18 passed |
| Full pytest | 548 passed, 3 warnings |
| Ruff | 0 errors |
| Format | 0 issues |
| Mypy | 0 errors (74 files) |

Baseline: 530 tests. Final: 548 tests (+18 new).

## 7. Compatibility analysis

- Domain Provenance: 5 new fields, all with defaults. Existing construction works unchanged.
- EvidenceEnvelope: new `provenance_record` field (Optional, default None). Existing `provenance: dict` preserved.
- Provenance.from_evidence(): carries parent_evidence_ids. Other new fields default to None/[].
- No breaking changes. All 530 existing tests pass.

## 8. Remaining limitations

1. **Provenance capture not wired.** Domain Provenance has new fields but no production code populates them yet. B6 will wire capture points.
2. **ProvenanceRecord is additive.** EvidenceEnvelope still uses `provenance: dict` as primary. `provenance_record` is optional.
3. **No ConversionResult diagnostics.** B3 will add structured diagnostics.
4. **from_evidence() has limited data.** Evidence lacks engine/model_id/source_hash. These default to "unknown"/None.

## 9. Git status

```
## feature/p15-security-release...origin/feature/p15-security-release
 M src/uvie/application/cache.py
 M src/uvie/application/perception_adapter.py
 M src/uvie/domain/enums.py
 M src/uvie/domain/evidence_envelope.py
 M src/uvie/domain/models.py
 M src/uvie/domain/perception.py
?? docs/ (reports + spec docs + B1/B2 reports)
?? tests/unit/test_b1_evidence_identity.py
?? tests/unit/test_b2_provenance.py
?? tests/unit/test_phase_a_contracts.py
```

- HEAD: `77f57cd` (unchanged)
- 6 modified source files (3 Phase A + 2 B1 + 1 B2)
- No commits made

## 10. Acceptance matrix

| Gate | Requirement | Result |
|---|---|---|
| Provenance model | 12 fields, all with defaults | ✅ Pass |
| ProvenanceRecord schema | Pydantic, typed, serializable | ✅ Pass |
| from_domain_provenance | Converts domain → record | ✅ Pass |
| to_domain_provenance | Converts record → domain with fallbacks | ✅ Pass |
| Round-trip | Domain → Record → Domain preserves data | ✅ Pass |
| from_evidence | Carries parent_evidence_ids | ✅ Pass |
| Envelope integration | provenance_record field additive | ✅ Pass |
| Backward compat | Existing provenance dict still works | ✅ Pass |
| Phase A regression | All tests pass | ✅ Pass |
| B1 regression | All tests pass | ✅ Pass |
| Ruff | 0 errors | ✅ Pass |
| Mypy | 0 errors | ✅ Pass |
| Format | 0 issues | ✅ Pass |
| Full suite | 548 passed | ✅ Pass |

**B2 PASS WITH LIMITATIONS**

All acceptance checks pass. Known limitations documented (provenance capture not wired, ProvenanceRecord additive, no ConversionResult diagnostics, from_evidence has limited data).

---

*B2 implementation report. Waiting for explicit authorization before B3.*