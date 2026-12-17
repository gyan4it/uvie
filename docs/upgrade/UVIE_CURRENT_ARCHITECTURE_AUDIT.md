# UVIE Current Architecture Audit (Phase 0, read-only)

## Repository

- Root: `C:\UVIE\uvie`
- Language: Python 3.11/3.12 (baseline). Runtime observed: 3.12.10 venv.
- Framework: FastAPI, MCP, pydantic, OpenCV, Pillow, NumPy, httpx, PyYAML.
- Git: repository present (default branch `main`).
- Package: `uvie` 0.1.0, editable install (`pip install -e ".[dev]"`).

## Architecture diagram (Mermaid)

```mermaid
flowchart TD
    Client[OpenCode / REST / SDK] --> MCP[MCP adapter tools.py]
    Client --> REST[FastAPI routes/api]
    MCP --> IAS[ImageAnalysisService]
    REST --> IAS
    IAS --> TR[TaskRouter]
    TR --> CV[OpenCVLayoutAnalyzer / PillowColorAnalyzer]
    TR --> OCR[TesseractOCRAdapter]
    TR --> VLM[OllamaAdapter]
    IAS --> RN[DefaultResultNormalizer]
    CV --> VA[MediaValidator + PathValidator]
    OCR --> VA
    VLM --> VA
    VA --> MS[MediaAsset storage_ref]
```

## Module inventory (src/uvie)

- `domain`: models, enums, errors, ports, config, schemas.
- `application`: config_loader, task_router, result_normalizer, image/color/document/layout/video/visual_reasoning services.
- `media`: image_processor, validator.
- `intelligence/cv`: color_analyzer, layout_analyzer.
- `intelligence/ocr`: tesseract_adapter.
- `intelligence/video`: video_processor.
- `adapters/models`: ollama_adapter.
- `adapters/mcp`: server, tools.
- `adapters/rest`: (package).
- `api`: app, routes, schemas, server.
- `security`: path_validator.
- `storage`: temp_store.
- `observability`: (package).
- `evaluation`: harness, metrics, report.

## Public interfaces

- MCP tools (7): `uvie_analyze_image`, `uvie_extract_colors`, `uvie_read_document`, `uvie_analyze_video`, `uvie_visual_question`, `uvie_analyze_layout`, `uvie_compare_images`.
- REST: FastAPI app factory (`api/app.py`, `api/routes.py`, `api/server.py`).
- CLI: `uvie = uvie.cli:main`.
- Python SDK: `sdk/python/client.py`.

## Configuration

- `config/default.yaml`: service, security (allowed_input_roots, max_image_bytes, max_video_bytes, max_pixels), processing (concurrency, video limits, temp retention), models (ollama base_url, model_id, timeout_seconds).
- Env overrides: `UVIE_*` with `__` section separator.
- `.env` / `.env.example` for local config.

## Known defects (confirmed)

1. `image_analysis_service.py:55-66`: layout path imports `Observation` and `Finding` from `uvie.domain.models`, but `Observation` does not exist (should be `ModelObservation` or similar). Wrapped in bare `except Exception: pass`, so layout via `image.analyze` silently no-ops. Separate `LayoutAnalysisService` works.
2. Ruff (src+tests): 4 errors (import sorting in `server.py`, `image_analysis_service.py`, `test_deterministic_metrics.py`; bare except S110).
3. Mypy: 1 error (`Observation` attr-defined).
4. `uvie_compare_images` returns placeholder "not yet implemented".
5. `analyze_video` routes through image service and raises TASK_UNSUPPORTED unless a video adapter exists.
6. Ollama model_id default is `CONFIGURE_AFTER_BENCHMARK` (not configured).
7. `uvie_analyze_layout` MCP tool returns model-inferred prose? Actually it calls OpenCVLayoutAnalyzer via image service (latent broken path); direct layout service works deterministically.
8. Path validation: default-deny; project workspace not allowed unless configured.

## Test coverage

- 139 tests passed, 2 warnings (starlette/httpx deprecation; PIL decompression bomb warning in test).
- Test suites: unit (media, color, layout, config, security, mcp tools, services), contract (error taxonomy, schemas), evaluation (deterministic metrics).
- Gaps: no real-model tests (opt-in `real_model`), no integration tests for MCP stdio end-to-end in CI, no PDF ingestion tests (not implemented).

## Dependency/resource profile

- Core: fastapi, pydantic, httpx, mcp, opencv-python, pillow, numpy, uvicorn, pyyaml.
- Dev: pytest, pytest-asyncio, ruff, mypy, types-pyyaml.
- Optional docs: mkdocs, mkdocs-material.
- VLM: Ollama external service (qwen2.5vl:3b), not bundled.
- OCR: Tesseract external.
- No lockfile observed; recommend `pip-audit`.

## Preserve / modify / deprecate recommendations

- Preserve: error taxonomy, path validator, media validator, config loader, MCP tool names, domain models, OpenCV layout analyzer, Tesseract adapter, color analyzer.
- Modify: `image_analysis_service` layout path (fix import or remove dead code); import sorting; ruff/mypy cleanup; `uvie_compare_images` implementation; video adapter.
- Deprecate (later): placeholder `analyze_video` routing through image service; `uvie_compare_images` placeholder message.

## Risk assessment

- Risk: changing allowed roots or staging could weaken security. Mitigate: keep default-deny, add explicit project registration.
- Risk: adding dependencies (OpenCV already present) no new heavy deps needed for Phase 1-3.
- Risk: VLM timeouts on large images. Mitigate: adaptive resolution/tiling in Phase 6.
- Risk: schema changes break MCP consumers. Mitigate: versioned schema + adapter layer.

## Baseline test plan

- Run `python -m pytest` (done: 139 passed).
- Run `ruff check src tests` (4 errors).
- Run `mypy src` (1 error).
- Safe baseline commands: `uvie --help`, load config, health check (not run in this audit; requires Ollama).

## Proposed files/modules for Phase 1

- `src/uvie/domain/config.py` (extend for staging, retries, worker counts)
- `src/uvie/application/config_loader.py` (migration)
- `src/uvie/security/path_validator.py` (project roots, staging)
- `src/uvie/storage/temp_store.py` (staging lifecycle)
- `src/uvie/domain/errors.py` (add error codes)
- Tests under `tests/unit/` and `tests/contract/`.

## Limitation-to-code mapping

- PATH_NOT_ALLOWED → `security/path_validator.py:resolve_allowed_path`, `media/validator.py:_resolve_and_check_path`.
- MODEL_TIMEOUT → `adapters/models/ollama_adapter.py:analyze_image` (httpx.Timeout 180s).
- Empty/inconsistent findings → `image_analysis_service.py` layout path silently catches; result_normalizer.
- Single-image only → MCP tools accept one source; no batch/queue module.
- No native PDF → no PDF ingestion module (media validator classifies PDF as document but no extraction).
- No comparison → `uvie_compare_images` placeholder.