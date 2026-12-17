# Phase 16.1 — Test Results

## Automated
- `pytest -q`: 203 passed, 3 warnings (third-party only).
- `ruff check src tests`: 0 errors.
- `ruff format --check src tests`: clean.
- `mypy src`: 0 errors.
- Benchmark smoke: 1 passed.
- Benchmark runner: 8/8 passed (100%).

## Real-world image test
- Staged image: `C:\UVIE\workspace\smoketest\test.png` (200x200 solid color).
- `uvie_analyze_image`: status completed; summary present; perception block present (schema 2.0, fusion with measured/ocr/model-inferred, graph 1 node). Elapsed ~2.5s.
- `uvie_perceive`: status completed; schema 2.0; fusion + graph present.
- `uvie_compare_images`: SSIM 1.0 on identical images.
- `uvie_audit_document`: runs on SET-3 PDF vs DOCX (overall "review"; tables pass; known text-granularity caveat).

## Backward compatibility
- `test_call_analyze_image_routes`: passes (summary == "A chart.", image_service called once, question/options preserved).
- `test_call_outside_allowed_root_rejected`: passes (PATH_NOT_ALLOWED).

## Known limitations
- Image quality analyzer may emit document-unaware "overexposed" warnings (pre-existing, documented).
- OCR on non-image (invalid PNG) bytes is swallowed (best-effort).
- Layout analysis on invalid image bytes is swallowed.
- VLM response quality depends on model availability (Ollama/qwen2.5vl:3b).
- Staging/ProjectRootRegistry primitives remain available but are not auto-invoked inside `_handle_analyze_image` (path security preserved via `_resolve_asset`).
