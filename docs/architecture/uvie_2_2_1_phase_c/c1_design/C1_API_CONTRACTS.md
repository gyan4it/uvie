# C1 — API Contracts

**Document:** UVIE 2.2.1 Phase C1 — Orchestrator Wiring Design Review  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## 1. MCP tool contracts (unchanged)

All 11 MCP tools retain their current input/output schemas. No changes to tool definitions.

| Tool | Input | Output | Change in C1 |
|---|---|---|---|
| `uvie_analyze_image` | source, question?, detail, include_colors, tiles | `{status, result: {request_id, summary, findings, evidence, measurements, limitations, model, timing_ms, perception}}` | Internal: calls orchestrator instead of `_run_unified_pipeline`. Output shape identical. |
| `uvie_perceive` | source, question? | `{status, result: {schema_version, job_id, regions, text_blocks, measurements, relationships, claims, issues, fusion, graph, engines, vlm, status}}` | Internal: calls orchestrator. Output shape identical. |
| `uvie_extract_colors` | source, palette_size | `{status, result: {colours, ...}}` | No change. |
| `uvie_read_document` | source | `{status, result: {text, spans, ...}}` | No change. |
| `uvie_analyze_video` | source, question?, max_frames, fps | `{status, result: {source, sampling, timeline, vlm_used, limitations}}` | No change. |
| `uvie_visual_question` | source, question | `{status, result: {...}}` | No change. |
| `uvie_analyze_layout` | source | `{status, result: {...}}` | No change. |
| `uvie_compare_images` | sources, method | `{status, result: {...}}` | No change. |
| `uvie_audit_document` | source, target | `{status, result: {...}}` | No change. |
| `uvie_tile_image` | source, tile_size, overlap, max_tiles | `{status, result: {tile_count, tiles}}` | No change. |
| `uvie_analyze_pdf` | source, question?, page_range, max_pages, raster_dpi, max_vlm_pages, vlm_threshold, max_tiles, tile_inference, total_timeout_s | `{status, result: {page_count, pages, ...}}` | No change (PDF handler unchanged in C1). |

## 2. REST endpoint contracts (existing + new)

### Existing (unchanged response shape)

| Endpoint | Method | Request | Response | Change in C1 |
|---|---|---|---|---|
| `/v1/health` | GET | — | `{status, service}` | No change. |
| `/v1/analyze/image` | POST | `AnalyzeImageRequest` | `{status, result: {request_id, summary, findings, measurements, limitations, model, timing_ms}}` | Internal: uses orchestrator. Error handling fixed. |
| `/v1/analyze/colors` | POST | `ExtractColorsRequest` | `{status, result: {colours, ...}}` | No change. |
| `/v1/analyze/document` | POST | `ReadDocumentRequest` | `{status, result: {text, spans, ...}}` | No change. |
| `/v1/analyze/layout` | POST | `AnalyzeLayoutRequest` | `{status, result: {regions, ...}}` | No change. |
| `/v1/analyze/video` | POST | `AnalyzeVideoRequest` | `{status: "completed", result: {...}}` or raw | Fix: wrap in `{status, result}`. |

### New (additive)

| Endpoint | Method | Request | Response |
|---|---|---|---|
| `/v1/perceive` | POST | `PerceiveRequest` (source, question?) | `{status, result: {schema_version, job_id, regions, text_blocks, measurements, relationships, claims, issues, fusion, graph, engines, vlm, status}}` |
| `/v1/analyze/visual_question` | POST | `VisualQuestionRequest` (source, question) | `{status, result: {request_id, summary, findings, ...}}` |

### New request schemas

```python
class PerceiveRequest(BaseModel):
    source: str
    question: str | None = None

class VisualQuestionRequest(BaseModel):
    source: str
    question: str
```

## 3. Error mapping

| Exception | MCP code | HTTP status | REST code |
|---|---|---|---|
| `MediaValidationError` | `MEDIA_INVALID` | 422 | `MEDIA_INVALID` |
| `PathSecurityError` | `PATH_NOT_ALLOWED` | 403 | `PATH_NOT_ALLOWED` |
| `ModelNotConfiguredError` | `MODEL_NOT_CONFIGURED` | 400 | `MODEL_NOT_CONFIGURED` |
| `AdapterUnavailableError` | `ADAPTER_UNAVAILABLE` | 503 | `ADAPTER_UNAVAILABLE` |
| `ModelTimeoutError` | `MODEL_TIMEOUT` | 504 | `MODEL_TIMEOUT` |
| `FileNotFoundError` | `FILE_NOT_FOUND` | 404 | `FILE_NOT_FOUND` |
| `ValueError` | `INVALID_ARGUMENT` | 400 | `INVALID_ARGUMENT` |
| `ValidationError` | `OUTPUT_SCHEMA_INVALID` | 422 | `OUTPUT_SCHEMA_INVALID` |
| Other | `INTERNAL_ERROR` | 500 | `INTERNAL_ERROR` |

## 4. Backward compatibility

- All existing MCP tool output shapes preserved.
- All existing REST endpoint response shapes preserved.
- New endpoints are additive (no breaking changes).
- Error handling is additive (new error codes, not removed).
- Config schema unchanged.

---

*Document: C1_API_CONTRACTS.md*  
*See C1_IMPLEMENTATION_PLAN.md for implementation tasks.*