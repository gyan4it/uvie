# 09 — Migration and Backward Compatibility

**Document:** UVIE 2.2.1 Engineering Correction Specification  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## 1. Legacy Interfaces to Preserve

| Interface | Location | Consumers | Preservation requirement |
|---|---|---|---|
| `AnalysisResult` dataclass | `models.py:86-99` | REST API, MCP tools, CLI, tests | Must remain constructible with same fields. |
| `Finding` dataclass | `models.py:54-63` | All analysis services | New fields must have defaults. |
| `Evidence` dataclass | `models.py:65-75` | All analysis services | New fields must have defaults. |
| `BoundingBox` dataclass | `models.py:17-26` | All CV services | Must remain (BBox becomes alias). |
| `Status` enum | `enums.py:30-33` | All services | Existing values (COMPLETED, ERROR) unchanged. |
| `Task` enum | `enums.py:12-19` | Router, services | All 7 values preserved. |
| `AnalysisRequest` dataclass | `models.py:42-51` | Services, router | No changes needed. |
| `ModelObservation` dataclass | `models.py:101-113` | ImageAnalysisService | No changes needed. |
| MCP tool names | `tools.py:372-384` | MCP clients | All 11 tool names preserved. |
| REST endpoints | `routes.py:136-193` | HTTP clients | All 5 endpoints preserved. Add new ones. |
| CLI commands | `cli.py:314-379` | CLI users | All 12 commands preserved. |
| Config schema | `config.py` | All | New fields must have defaults. |
| Evidence envelope | `evidence_envelope.py` | Tests | Additive, no breaking changes. |

---

## 2. Proposed Replacements

| Current | Replacement | Phase | Notes |
|---|---|---|---|
| `BBox` (perception.py) | `BBox = BoundingBox` alias | A | No code change needed at call sites. |
| `Claim` (perception.py) | Explicit conversion functions | A | `finding_to_claim()` and `claim_to_finding()` in perception_adapter.py. No alias (constructor incompatibility). |
| `Provenance` (perception.py) | `Provenance.from_evidence()` factory | A | Provenance becomes a view. |
| `DefaultTaskRouter` (task_router.py) | `PolicyTaskRouter` (routing.py) | B | Deprecate DefaultTaskRouter. |
| `_FakeTaskRouter` (app.py) | `PolicyTaskRouter` | B | Replace in create_default_app. |
| `_run_unified_pipeline` (tools.py) | `VisualReasoningOrchestrator.reason()` | C | Extract to application service. |
| `PerceptionResult` as dict | `PerceptionResult` typed dataclass | C | Use `.to_dict()` for serialization. |
| `Status` as str in PerceptionResult | `Status` enum | A | Update to_dict() to serialize `.value`. |

---

## 3. Deprecation Strategy

### 3.1 Soft deprecation (Phase A-C)

1. Add new canonical types alongside old ones (additive).
2. Add aliases so old names continue to work.
3. Add deprecation warnings (Python `warnings.warn(DeprecationWarning, ...)`) to old types.
4. Update internal code to use canonical types.
5. Keep old types functional for at least one minor version.

### 3.2 Hard deprecation (Phase F+)

1. Remove deprecated aliases after all consumers are migrated.
2. Remove old types if no external consumers exist.
3. Bump major version if breaking changes are introduced.

### 3.3 Deprecation timeline

| Version | Action |
|---|---|
| 2.2.2 | Add aliases, deprecation warnings. |
| 2.3.0 | Remove `BBox`, `Claim` aliases (use canonical). |
| 3.0.0 | Remove `AnalysisResult` (use `PerceptionResult` only). |

---

## 4. API Response Compatibility

### 4.1 Existing responses (preserved)

| Endpoint | Response shape | Change |
|---|---|---|
| `POST /v1/analyze/image` | `{status, result: {request_id, summary, findings, evidence, measurements, limitations, model, timing_ms}}` | No change. Add `perception` key (additive). |
| `POST /v1/analyze/colors` | `{status, result: {colours, ...}}` | No change. |
| `POST /v1/analyze/document` | `{status, result: {text, spans, ...}}` | No change. |
| `POST /v1/analyze/layout` | `{status, result: {regions, ...}}` | No change. |
| `POST /v1/analyze/video` | `{status: "completed", result: {...}}` or raw | Fix: wrap in `{status, result}` for consistency. |

### 4.2 MCP tool responses (preserved)

All 11 MCP tool response shapes are preserved. New capabilities are additive (new tools or new fields in existing responses).

### 4.3 New REST endpoints (additive)

| Endpoint | Purpose | Phase |
|---|---|---|
| `POST /v1/analyze/visual_question` | Visual Q&A | C |
| `POST /v1/compare/images` | Image comparison | C |
| `POST /v1/perceive` | Perception v2.0 | C |
| `POST /v1/audit/document` | Document audit | C |
| `POST /v1/tile/image` | Tile planning | C |
| `POST /v1/analyze/pdf` | PDF analysis | C |

---

## 5. Data Conversion Requirements

### 5.1 AnalysisResult → PerceptionResult

`perception_adapter.to_perception_result()` handles conversion. Must be updated to:
- Populate `status` field (from `AnalysisResult.status`).
- Populate `Claim.statement` from `Finding.description`.
- Populate `Claim.status` from `Finding` (default `MODEL_INFERRED`).
- Populate `Evidence.engine`, `model_id`, `coordinate_space`, `source_hash`.
- Populate `Region.bbox` from `Finding` coordinates (if available).

### 5.2 PerceptionResult → dict

`PerceptionResult.to_dict()` handles serialization. Must handle:
- `Status` enum → `.value`.
- `BoundingBox`/`BBox` → `{x_min, y_min, x_max, y_max, space, source_width, source_height}`.
- `Finding`/`Claim` → `{finding_id, category, label, description, source_type, confidence, evidence_refs, attributes, status, statement, confidence_basis}`.
- `Evidence` → `{evidence_id, kind, asset_ref, coordinates, timestamp_ms, text_excerpt, method, limitations, engine, model_id, coordinate_space, source_hash, preprocessing}`.

### 5.3 Legacy data migration

- No database or persistent data store. All data is in-memory or file-based (cache, job queue).
- Cache entries are invalidated by schema version bump.
- Job queue entries are backward-compatible (no schema change).

---

## 6. Migration Risks

| Risk | Mitigation |
|---|---|
| Aliasing `BBox = BoundingBox` may confuse static analysis | Mypy sees them as identical (beneficial). Document in code comments. |
| `Finding.status` default `MODEL_INFERRED` may be wrong for CV findings | Callers must explicitly set `status=EvidenceStatus.MEASURED`. Add lint rule or test. |
| `Claim` → `Finding` alias means `Claim.statement` maps to `Finding.statement` (new field) | Existing `Claim` construction uses `statement`. `Finding` construction uses `description`. Both work. Mixing may cause inconsistency. Document convention: use `statement` in perception context, `description` in legacy context. |
| Removing `_run_unified_pipeline` from tools.py may break MCP clients | MCP response shape is preserved. Internal refactoring only. |
| Adding REST endpoints may conflict with existing routes | New endpoints use distinct paths. No conflicts. |
| Cache schema version bump invalidates all cached VLM results | Acceptable — cache is best-effort. Re-run inference on first request. |

---

*Document 09 of 10. See `10_FINAL_ENGINEERING_DECISION.md` for the final decision.*
