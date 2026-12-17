# Phase 16.1 — Implementation

## Changes made
1. Refactored `src/uvie/adapters/mcp/tools.py`:
   - Renamed `_handle_perceive` body to `_run_unified_pipeline(self, asset, question, options=None)` returning `(perception, legacy_result)`.
   - Added `_handle_perceive` wrapper that resolves asset and delegates.
   - Rewrote `_handle_analyze_image` to run the unified pipeline and adapt output (legacy fields + `perception` block).
   - VLM step now accepts `options` (detail/include_colors) and captures the `AnalysisResult` as `legacy_result`.

## Quality gates
- `ruff check src tests`: 0 errors
- `ruff format --check src tests`: clean
- `mypy src`: 0 errors
- `pytest`: 203 passed, 3 warnings

## New integration
- Image quality analysis: best-effort via ImageQualityAnalyzer (wrapped; failures swallowed).
- Geometry: best-effort via OpenCVLayoutAnalyzer.
- OCR: best-effort via document service + ocr_to_text_blocks.
- Tiling: metadata only (TilingEngine.plan).
- VLM routing: PolicyTaskRouter (existing).
- Evidence fusion: EvidenceFusion.fuse.
- PerceptionResult v2.0 + PerceptionGraph: built from unified data.
- Project root / path security: unchanged (_resolve_asset, resolve_allowed_path).
- Staging: unchanged (not invoked in this phase; primitives remain available).

## Backward compatibility
- All legacy fields preserved in `uvie_analyze_image` output.
- Unified data additive under `perception`.
- `uvie_perceive` unchanged (still returns full v2).
- All 203 existing tests pass.
