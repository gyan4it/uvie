# Phase 15.1 Baseline

## Environment
- OS: Windows 11 (build 26300)
- Python: 3.12.10 (venv)
- UVIE version: 0.1.0
- Ollama: reachable (http://127.0.0.1:11434)
- Available models: qwen2.5vl:3b (vision), qwen2.5:1.5b, qwen2.5:1.5b-local
- Tesseract: installed at C:\Program Files\Tesseract-OCR\tesseract.exe (v5.4.0)
- PyMuPDF: installed (pymupdf 2.x)

## Baseline test results
- `python -m pytest`: 203 passed, 3 warnings (5.91s)
- `ruff check src tests`: 0 errors
- `mypy src`: 0 errors
- `pytest tests/evaluation/test_benchmark_smoke.py -m evaluation`: 1 passed

## Existing known failures
None (all tests pass).

## Existing limitations
- Staging/primitives not wired into MCP/REST services.
- Project roots stored separately from config.
- SSIM simplified.
- Quality analysis does not trigger preprocessing.
- Resource monitoring incomplete.
- VLM cases skipped in benchmarks (model not configured in test env, but Ollama is available at runtime).
- DOCX metadata stale (cosmetic, unrelated to UVIE).