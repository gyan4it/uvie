# UVIE Baseline Behavior (Phase 0)

## Environment

- Python: 3.12.10 (venv)
- OS: Windows 11
- VLM: Ollama (qwen2.5vl:3b configured in practice; default config value `CONFIGURE_AFTER_BENCHMARK`)
- OCR: Tesseract installed at `C:\Program Files\Tesseract-OCR\tesseract.exe` (v5.4.0)
- CV: OpenCV 4.x, Pillow, NumPy

## Commands tested

- `python -m pytest` → **139 passed, 2 warnings** (3.06s).
- `ruff check src tests` → **0 errors** (fixed import sorting in server.py, image_analysis_service.py, test_deterministic_metrics.py).
- `mypy src` → **0 errors** (fixed `Observation` → `ModelObservation` in image_analysis_service.py).

## Existing behavior summary

- Image analysis: path validation → media validation → task routing → adapter (Ollama) → result normalizer. Returns summary, findings, evidence, measurements, limitations, model metadata, timing.
- Layout analysis: `uvie_analyze_layout` MCP tool calls `ImageAnalysisService.analyze(task=image.layout)`, which attempts OpenCV layout analyzer but silently fails due to missing `Observation` import; direct `LayoutAnalysisService` works and returns deterministic geometry.
- Color analysis: deterministic Pillow-based palette.
- Document OCR: Tesseract adapter via `uvie_read_document`.
- Video: processor exists but MCP `uvie_analyze_video` routes through image service (raises TASK_UNSUPPORTED).
- Comparison: placeholder only.

## Baseline limitations confirmed

- Restrictive allowed roots (PATH_NOT_ALLOWED) with no staging.
- High-res VLM timeouts (180s default).
- Layout via MCP path silently no-ops due to import bug.
- Single-image only; no batch/resume.
- No native PDF ingestion.
- No confidence calibration; model self-report not calibrated.