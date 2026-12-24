# C1.4 — Production Provenance Capture and Evidence Lineage: Implementation Report

- Phase: UVIE 2.2.1, Phase C1 (C1.4 only; C1.5/C1.6 not started)
- Date: 2026-12-24
- Branch: `feature/p15-security-release` (HEAD at start: `77f57cd7ad4359adb3761015608520e566f14b51`)
- Status: **PASS WITH LIMITATIONS** (see `C1_4_REMAINING_LIMITATIONS.md`)
- Commit/push/merge: none. All Phase A, Phase B, C1 design and C1.1–C1.4 work remains uncommitted, as instructed.

---

## 1. Decision

Implement C1.4 by **populating the existing Phase B domain `Provenance`** inside the five existing
application services and aggregating it in the canonical orchestrator, rather than introducing any
new provenance model.

Eight implementation decisions (D1–D8):

| # | Decision | Rationale |
|---|----------|-----------|
| D1 | `uvie.domain.perception.Provenance` stays the **only authoritative** provenance representation. `ProvenanceRecord` / `EvidenceEnvelope` are used for typed serialisation only. | C1.4.3; Phase B `03_PROVENANCE_ARCHITECTURE.md`; no competing model. |
| D2 | One small shared helper module, `uvie/application/provenance_capture.py`, owns construction, hashing, lineage normalisation, serialisation and envelope creation. | Five services need identical logic; a single helper genuinely removes duplication (C1.4.5). |
| D3 | `AnalysisResult` gains one **optional** field `provenance` (`Provenance` or `None`, default `None`); attached with `dataclasses.replace`, not by changing the `ResultNormalizer` port. | Domain contract is additive; custom normalisers keep working (proven by `test_analyze_routes_and_normalizes`). |
| D4 | Service methods gain **keyword-only optional** `parent_evidence_ids`. When absent, document/layout/colour/video create and emit a genuine source-`Evidence`; image does not invent one. | C1.4.4 real lineage, no fabricated parents, no breaking change for existing callers/doubles. |
| D5 | C1.3 `InferenceDiagnostics` is captured through the **existing** `on_diagnostics` callback + a `ContextVar`, wired once in `default_dependencies.py`. Only `model_id` and `duration_ms` cross into domain provenance. | C1.4.6: no duplicate inference, no VIRL invocation for provenance, no reliability categories as domain facts. |
| D6 | The unified v2.0 perception payload (`reason_perception`) is **not** given provenance keys; measurement channels are explicitly stripped of them (`without_provenance`). | Hard C1.1 cross-run parity contract (evidence in §7 and in the backward-compatibility report). |
| D7 | `reason()` (compound visual question) exposes the aggregated provenance block **and** one typed `EvidenceEnvelope`. | ADR-06 (envelope in orchestrator output); no parity constraint on this surface. |
| D8 | MCP video keeps its own result shape and **additively inherits** the video service's `provenance`, `source_evidence`, `evidence`, `frames`; per-frame VLM calls receive the frame's real evidence id as parent when the image service is the real `ImageAnalysisService`. | C1.4.5 video→frame/temporal lineage on both transports without legacy-double breakage. |

## 2. C1.4.1 — Audit of the existing provenance model (findings)

| Type | Fields / semantics found | Gap before C1.4 |
|------|--------------------------|-----------------|
| `domain/perception.Provenance` | 12 fields: `engine`, `method`, `model_id`, `coordinate_space`, `source_hash`, `timestamp`, `preprocessing`, `model_digest`, `adapter`, `duration_ms`, `parent_evidence_ids`, `transformation_history`. `from_evidence()` honestly defaults engine/model/hash to unknown/None. | Never constructed by any of the five production services. |
| `domain/evidence_envelope.ProvenanceRecord` | Mirrors all 12 fields; `from_domain_provenance()` / `to_domain_provenance()` lossless except documented enum/datetime string conversion. | Unused by services. |
| `EvidenceEnvelope` | Has both `provenance` (dict) and `provenance_record` (optional `ProvenanceRecord`); `from_uvie_evidence()` factory. | Not produced by the orchestrator. |
| `domain/models.Evidence` | UUID `evidence_id`, `str_id`, `asset_ref`, `timestamp_ms`, `method`, `parent_evidence_ids`. | Not created for submitted assets or sampled frames. |
| `Finding` / `Claim` | `parent_evidence_ids` present on both; `finding_to_claim()` / `claim_to_finding()` already preserve them. | `finding_to_claim_with_diagnostics()` did not list the field as preserved (fixed). |
| `AnalysisResult` | No provenance field. | Added optionally (D3). |
| `InferenceDiagnostics` (C1.3) | `model_id`, `duration_ms`, `outcome`, `retry_count`, `attempts`, `failure_category`, `recovery_outcome`, `deadline_exceeded`, `cancellation_supported`, `claim_count`, `schema_valid`; emitted via `uvie.virl_inference` logger + `on_diagnostics`. | Never connected to domain provenance. |

Duplicate/untyped representations found: OCR adapter returns its own **untyped** `provenance` dict
(`engine`, `engine_version`, `language`, `preprocessing`, `coordinate_space`). It is preserved and
merged (adapter-owned keys stay authoritative) instead of being replaced.

## 3. C1.4.2 — Audit of the five services (before → after)

| Service | Before | After (C1.4) |
|---------|--------|--------------|
| `ImageAnalysisService` | Routed `adapter.analyze_image()` → `DefaultResultNormalizer`; plain `AnalysisResult`. | Real domain provenance on the result; VLM cache-hit transformation recorded; optional parent lineage; C1.3 diagnostics reused. Non-VLM `image.layout` shortcut reuses the layout service's typed provenance. No non-VLM operation is routed through the reliability adapter. |
| `DocumentAnalysisService` | Returned OCR adapter dict incl. untyped `provenance`. | Adds the 12 domain fields (engine/method/adapter/hash/duration/lineage/transform), keeps OCR-owned keys, emits source evidence. |
| `LayoutAnalysisService` | Passed through analyzer dict. | Adds provenance with real analyzer identity, source hash, measured duration, source evidence. |
| `ColorAnalysisService` | Passed through analyzer dict. | Adds provenance; actual palette size recorded in `method`. |
| `VideoAnalysisService` | `probe`/`sampling`/`frames` dict; frames had no identity. | Adds provenance + genuine source evidence + per-frame `Evidence` (UUID, `timestamp_ms`, `parent_evidence_ids`) and `evidence` list. |

## 4. Service coverage matrix (fields actually populated)

`real` = measured/observed at runtime; `default` = Phase B default, not a measurement; `None` =
unavailable (never invented); `[]` = empty (none occurred); `caller` = caller-supplied or created
source evidence.

| Field | Image (VLM) | Document (OCR) | Layout | Colour | Video |
|-------|-------------|----------------|--------|--------|-------|
| `engine` | `"uvie"` | adapter `engine` (e.g. `tesseract`) | analyzer engine/class name | analyzer class name | processor class name |
| `method` | `vlm_image_analysis` | `ocr_extract` | `layout_analysis` | `color_palette_extraction(palette_size=N)` | `video_probe_and_frame_sampling` |
| `model_id` | real observation/diagnostics id | `None` | `None` | `None` | `None` |
| `model_digest` | real adapter identity, **only if already fetched** (cache enabled), else `None` | `None` | `None` | `None` | `None` |
| `adapter` | routed adapter name | OCR adapter class name | analyzer class name | analyzer class name | processor class name |
| `coordinate_space` | `default` pixel | adapter-reported | analyzer-reported | `default` pixel | `default` pixel |
| `source_hash` | real chunked sha256 | real sha256 (≤64 MiB) | real sha256 (≤64 MiB) | real sha256 (≤64 MiB) | real sha256 (≤64 MiB), else `None` |
| `timestamp` | real capture time | real | real | real | real |
| `duration_ms` | VIRL diagnostics duration, else measured wall time | measured | measured | measured | measured (probe+frames) |
| `preprocessing` | `[]` | adapter-reported steps | analyzer-reported or `[]` | `[]` | `[]` |
| `parent_evidence_ids` | caller or `[]` | caller or created source evidence | caller or created source evidence | caller or created source evidence | caller or created `video_source` evidence |
| `transformation_history` | `[]`, or `observation_loaded_from_vlm_cache` on cache hit | `ocr_boxes_mapped_to_source_coordinates` iff a transform was applied | analyzer-reported or `[]` | `[]` | `video_probe`, `frame_sampling:opencv_uniform_sampling(...)` |
| Extra evidence emitted | none (no invented parent) | `source_evidence` | `source_evidence` | `source_evidence` | `source_evidence`, per-frame `evidence_id`/`parent_evidence_ids`, `evidence[]` |

Orchestrator `reason()` adds a pipeline-level `Provenance` (`engine="uvie"`,
`method="visual_reasoning_perception_pipeline"`, real `source_hash` + measured `duration_ms`,
`parent_evidence_ids` = run source + component parents,
`transformation_history` = `capability_completed:<name>` for capabilities that really produced
provenance) plus the component list, evidence records, `not_captured` list and a typed envelope.

## 5. Lineage implementation (C1.4.4)

- UUID identity is preserved end-to-end; `str_id` is the serialised form used in `parent_evidence_ids`.
- `normalize_parent_ids()` deduplicates, preserves order, drops empty values and self-references.
- **Resolvability invariant:** every parent id referenced by a service result is emitted in the same
  payload (`source_evidence`, `evidence[]`, or the orchestrator's `evidence_records`). No dangling
  or invented parents.
- Multi-parent outputs are supported at every service (`parent_evidence_ids` accepts many parents)
  and at pipeline level (run source + all component parents).
- Typed `PerceptionGraph` relationships are untouched; provenance never duplicates graph edges.

## 6. VIRL connection (C1.4.6)

- `default_dependencies.build_default_dependencies()` passes `on_diagnostics=diagnostics_callback()`
  to the **single existing** `ReliableVisionAdapter`. No second adapter, model instance or VIRL call.
- `ImageAnalysisService.analyze()` opens a fresh `ContextVar` scope (`bind_diagnostics()`), performs
  **one** `analyze_image()` call, then reads the emitted diagnostics.
- Only `model_id` and `duration_ms` are mapped (`diagnostics_provenance_fields`). Retries, timeouts,
  failure categories, recovery outcome, deadline/cancellation flags, claim counts and schema validity
  stay in the C1.3 diagnostics channel (logger + `VIRLInferenceError.diagnostics`).
- MCP and REST share the identical service graph, so both see the same provenance behaviour.

## 7. Conversion, serialisation and failure semantics (C1.4.7 / C1.4.8)

- `Provenance` ↔ `ProvenanceRecord` round-trip verified for all 12 fields; envelope carries equal
  typed and untyped provenance; `finding_to_claim()` / `claim_to_finding()` and their
  `*_with_diagnostics()` variants preserve `parent_evidence_ids`.
- The v1 `_result_to_dict()` (MCP and REST) is **unchanged**; the v2.0 perception payload is
  **unchanged**; `without_provenance()` keeps historical measurement channels free of the new keys.
- Success: full real provenance. Partial: failed capabilities appear in `not_captured`, valid
  evidence from other capabilities is preserved. Adapter/model failure, timeout, invalid input and
  conversion failure: the original exception / `VIRLInferenceError` propagates (no new public error
  contract) and **no** success provenance is produced. Empty results (e.g. zero sampled frames)
  produce provenance for the work actually done, with empty collections rather than invented items.

## 8. Files changed in C1.4

New:
- `src/uvie/application/provenance_capture.py`
- `tests/unit/test_c1_4_production_provenance.py` (35 tests)
- the five C1.4 reports in this directory.

Modified:
- `src/uvie/domain/models.py` (optional `AnalysisResult.provenance`)
- `src/uvie/application/image_analysis_service.py`
- `src/uvie/application/document_analysis_service.py`
- `src/uvie/application/layout_analysis_service.py`
- `src/uvie/application/color_analysis_service.py`
- `src/uvie/application/video_analysis_service.py`
- `src/uvie/application/visual_reasoning_service.py` (`reason()` aggregation, `_tiled_legacy_result` provenance, measurement projection)
- `src/uvie/application/default_dependencies.py` (diagnostics callback wiring)
- `src/uvie/application/perception_adapter.py` (diagnostics now list `parent_evidence_ids` as preserved)
- `src/uvie/adapters/mcp/tools.py` (legacy measurement projection, additive video lineage/provenance)

No deletions, no commits, no resets, no test weakening, no new dependencies.

## 9. Validation summary

`python -m pytest -q` → **770 passed, 3 warnings** (735 baseline + 35 new).
`ruff check src tests` → clean. `ruff format --check src tests` → 152 files already formatted.
`mypy src` → no issues in 77 source files. Focused 22-file regression → **455 passed**.
Details and exact commands: `C1_4_TEST_AND_VALIDATION_REPORT.md`.
