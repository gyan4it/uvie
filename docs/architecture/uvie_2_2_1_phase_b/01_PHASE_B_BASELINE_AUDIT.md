# 01 — Phase B Baseline Audit

**Document:** UVIE 2.2.1 Phase B — Evidence and Provenance Architecture  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`  
**Branch:** `feature/p15-security-release`  
**HEAD:** `77f57cd7ad4359adb3761015608520e566f14b51`  
**Phase A status:** PASS WITH LIMITATIONS (closure audit complete)

---

## 1. Repository Baseline

| Field | Value |
|---|---|
| Repository | `C:\UVIE\uvie` |
| Branch | `feature/p15-security-release` |
| HEAD | `77f57cd7ad4359adb3761015608520e566f14b51` |
| Working tree | 3 modified source files + 19 untracked (Phase A work + spec docs) |
| Python | 3.12.10 (venv) |
| Tests | 506 passed, 3 warnings |
| Ruff | 0 errors |
| Mypy | 0 errors (74 files) |

### Phase A modifications (uncommitted)

| File | Change |
|---|---|
| `src/uvie/domain/enums.py` | Status enum: 2→8 values. SourceType: added UNKNOWN. |
| `src/uvie/domain/perception.py` | PerceptionResult.status: str→Status. BBox alias. Provenance.from_evidence(). Claim.attributes field. to_dict() updated. |
| `src/uvie/application/perception_adapter.py` | _normalize_source_type(), _SOURCE_TO_STATUS, finding_to_claim(), claim_to_finding(), to_perception_result() updated. |
| `tests/unit/test_phase_a_contracts.py` | 83 tests (55 original + 28 added across correction passes). |

---

## 2. Existing Evidence Implementations

### 2.1 Domain models (models.py)

| Type | Fields | Purpose |
|---|---|---|
| `BoundingBox` | x_min, y_min, x_max, y_max, space, source_width, source_height | Geometry |
| `MediaAsset` | asset_id (UUID), media_type, source_name, mime_type, sha256, width, height, duration_ms, created_at, storage_ref | Input asset |
| `Finding` | finding_id (UUID), category, label, description, source_type (SourceType), confidence, evidence_refs (list[UUID]), attributes | Semantic assertion (legacy) |
| `Evidence` | evidence_id (UUID), kind, asset_ref (UUID), coordinates, timestamp_ms, text_excerpt, method, limitations | Evidence record (legacy) |
| `ModelMetadata` | adapter, model_id, runtime, prompt_version, timing_ms | Model provenance |
| `AnalysisResult` | request_id, api_version, status (Status), task, summary, findings, evidence, measurements, limitations, model, timing_ms | Legacy result |
| `ModelObservation` | summary, findings, evidence, measurements, limitations, model_id, runtime, prompt_version, timing_ms | Adapter output |

### 2.2 Perception models (perception.py)

| Type | Fields | Purpose |
|---|---|---|
| `BBox` (= BoundingBox) | alias | Geometry (Phase A) |
| `Provenance` | engine, method, model_id, coordinate_space, source_hash, timestamp, preprocessing | Lineage metadata |
| `Region` | region_id, region_type, bbox, area, source, method, status (EvidenceStatus), confidence, confidence_basis, evidence_refs | CV region |
| `TextBlock` | block_id, text, bbox, reading_order, source, engine, confidence, confidence_basis, status | OCR text |
| `Measurement` | measurement_id, name, value, unit, bbox, method, source, status | CV measurement |
| `Claim` | claim_id, statement, source, status (EvidenceStatus), confidence, confidence_basis, evidence_refs, attributes | Semantic assertion (perception) |
| `Issue` | issue_id, code, message, severity, stage | Issue record |
| `EngineInfo` | name, version, status | Engine metadata |
| `PerceptionInput` | name, input_type, sha256 | Input metadata |
| `PerceptionPage` | page_number, width, height, coordinate_space | Page metadata |
| `PerceptionResult` | schema_version, job_id, input, page, regions, text_blocks, objects, measurements, relationships, claims, issues, engines, status (Status), provenance (Provenance) | v2.0 perception contract |

### 2.3 Evidence envelope (evidence_envelope.py)

Pydantic model bridging UVIE and LiGeo. 10 classes: EvidenceTier, VerificationStatus, SourceSubsystem, EvidenceKind, Confidence, Verification, Timing, Source, PageRef, EvidenceEnvelope. Factory methods: from_uvie_evidence, from_ligeo_issue, from_ligeo_vir, from_uvie_inference_result, from_uvie_analysis_result. to_vir() exports LiGeo-compatible subset.

### 2.4 Evidence fusion (evidence_fusion.py)

`EvidenceFusion.fuse(cv_measurements, ocr_blocks, vlm_claims, vlm_summary)` returns `FusedEvidence` with measured, ocr_detected, model_inferred, cross_validated, conflicts, provenance. Conflict detection: numeric count mismatch (simplistic). Cross-validation: substring matching (coarse).

### 2.5 VIRL (virl.py)

`VisionInferenceReliabilityLayer`: InferenceRequest, InferenceResult, InferenceOutcome (10 outcomes), ClaimExtractor, build_request, classify_response, process_response, to_fusion_claims. Test-only (not wired in production).

### 2.6 Perception graph (perception_graph.py)

`PerceptionGraph` with GraphNode, GraphEdge. `build_perception_graph(result)` creates nodes for page/regions/text blocks and edges for contains/overlaps/above/below/left_of/aligned/contains (text in region).

### 2.7 Cache (cache.py)

`CacheManager` with fingerprint-based caching. Used by ImageAnalysisService for VLM observations (only if no findings/evidence).

### 2.8 Job queue (job_queue.py)

`JobQueue`, `JobStore`, `JobManifest` with resumable job tracking. CLI commands: `uvie job create/status`. Not wired into PDF flow.

---

## 3. Identified Gaps (Phase B scope)

| Gap | Description | Phase B objective |
|---|---|---|
| G-01 | Evidence identity not stable across conversions. Finding.finding_id (UUID) → Claim.claim_id (str) → back is lossy (new UUID if not valid). | B1: Canonical evidence identity |
| G-02 | JobQueue/CacheManager not wired into PDF flow. | B6: Evidence fusion readiness |
| G-03 | No conversion diagnostics. Information loss is silent. | B3: Conversion diagnostics |
| G-04 | No evidence relationships (SUPPORTS, CONTRADICTS, etc.). | B4: Evidence relationships |
| G-05 | No evidence validation rules. | B5: Evidence validation |
| G-06 | EvidenceFusion conflict detection is simplistic (numeric only). | B6: Evidence fusion integration |
| G-07 | VIRL not wired in production. | B6: Evidence fusion integration |
| G-08 | Provenance.from_evidence() has limited data (Evidence lacks engine/model_id). | B2: Provenance architecture |
| G-09 | No parent-child evidence relationships. | B4: Evidence relationships |
| G-10 | EvidenceEnvelope.provenance is dict[str, Any], not typed. | B2: Provenance architecture |

---

## 4. Existing Test Coverage

- 506 tests passing (3 warnings).
- Phase A contract tests: 83 tests in test_phase_a_contracts.py.
- VIRL tests: 29 tests in test_virl.py.
- Evidence fusion tests: test_evidence_fusion.py.
- Perception contract tests: test_perception_contract.py.
- Perception graph tests: test_perception_graph.py.

---

## 5. Baseline Verification Summary

- Repository: `C:\UVIE\uvie`, branch `feature/p15-security-release`, HEAD `77f57cd`.
- Phase A: PASS WITH LIMITATIONS (closure audit complete).
- 3 modified source files (enums.py, perception.py, perception_adapter.py).
- 1 modified test file (test_phase_a_contracts.py, 83 tests).
- 11 spec documents + 2 reports + 1 closure audit report (untracked).
- Ruff: 0 errors. Mypy: 0 errors. Pytest: 506 passed.

---

*Document 01 of 11. See `02_EVIDENCE_IDENTITY_SPECIFICATION.md` for evidence identity design.*
