# Phase 16.1 — Architecture: Unified Image Perception Pipeline

## Scope
Integrate the upgraded perception components (Phases 0–15 + 15.1) into the primary image-analysis MCP tool `uvie_analyze_image`, so it becomes a unified, evidence-based perception pipeline. PDF and video are out of scope.

## Current pipeline (before)
`uvie_analyze_image` → `_resolve_asset` → `ImageAnalysisService.analyze` (VLM only) → `_result_to_dict` (legacy AnalysisResult).

## Target pipeline (after)
```
Image Input
  ↓
Validation + Path Security (_resolve_asset, resolve_allowed_path)
  ↓
Dimension population (PIL)
  ↓
Image Quality Analysis (ImageQualityAnalyzer) — best effort
  ↓
Deterministic Geometry (OpenCVLayoutAnalyzer) — best effort
  ↓
OCR (TesseractOCRAdapter via document service) — best effort
  ↓
Adaptive Tiling (TilingEngine, metadata only)
  ↓
Policy-Based VLM Routing (PolicyTaskRouter → Ollama/qwen2.5vl:3b)
  ↓
Evidence Fusion (EvidenceFusion)
  ↓
PerceptionResult v2.0 + PerceptionGraph
  ↓
Structured MCP Output (legacy fields + "perception" block)
```

## Implementation strategy
- Extracted the body of `_handle_perceive` into a reusable `_run_unified_pipeline(asset, question, options)` returning `(perception_dict, legacy_result)`.
- `_handle_perceive` now delegates to the helper (no behavior change).
- `_handle_analyze_image` now calls the helper and adapts output: legacy `AnalysisResult` fields are preserved (backward compat) and unified data is exposed under a `"perception"` key (schema v2.0: regions, text_blocks, measurements, relationships, claims, issues, fusion, graph, engines, status).
- All deterministic steps are best-effort (wrapped in try/except); VLM failure is surfaced via the legacy result being None.

## Backward compatibility
- Existing fields (request_id, api_version, task, summary, findings, evidence, measurements, limitations, model, timing_ms) remain.
- `measurements` remains a dict (legacy) with detail/include_colors recorded.
- New unified data is additive under `perception`.
- Existing tests (`test_call_analyze_image_routes`) still pass.

## Files changed
- `src/uvie/adapters/mcp/tools.py` — `_run_unified_pipeline`, `_handle_perceive`, `_handle_analyze_image`.
