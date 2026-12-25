# UVIE 2.2.1 — Phase D4: Runtime Diagnostics and Lifecycle Management

## 1. Purpose

Phase D4 adds on-demand runtime diagnostics, coordinated resource ownership, graceful shutdown,
and operational reliability guidance without changing Phase A–C behavior or adding heavyweight
services.

## 2. Runtime architecture

Runtime components:

- `UvieConfig`: validated configuration.
- `OllamaModelService`: owns the shared Ollama HTTP client and on-demand model diagnostics.
- `OllamaAdapter`: shares the service client and does not close it.
- `DefaultDependencies`: owns the Ollama service and exposes `close()`.
- FastAPI application: stores `ollama_service` and closes it during lifespan shutdown.
- MCP server: stores `ollama_service` and closes it in `main()` finally.
- `RuntimeDiagnosticsService`: collects bounded, on-demand diagnostic checks.

No continuous high-frequency monitoring is used.

## 3. Diagnostic severity and error categories

Severity levels:

- `INFO`: normal or optional condition.
- `WARNING`: degraded but usable condition.
- `ERROR`: failed or unsupported condition.
- `CRITICAL`: reserved for severe resource or security failure.

Checks include:

- Python version.
- Configuration validity.
- Allowed input roots.
- Ollama status.
- Resource availability.
- Temporary storage writability.
- Model configuration.

## 4. Resource ownership

- `OllamaModelService` owns its HTTP client.
- `OllamaAdapter` uses a shared client and does not close it.
- `DefaultDependencies.close()` releases the Ollama service.
- FastAPI lifespan releases `app.state.ollama_service`.
- MCP `main()` releases the server's Ollama service in `finally`.

Shutdown is best-effort and idempotent for the service client.

## 5. Startup and shutdown sequence

Startup:

1. Load and validate configuration.
2. Construct shared dependencies.
3. Construct MCP server or FastAPI app.
4. Start transport.
5. No blocking model availability check is performed at startup.

Shutdown:

1. Transport stops.
2. FastAPI lifespan or MCP `close()` releases the Ollama service.
3. Shared HTTP client is closed.
4. Process exits.

Partial initialization failures propagate normally; no partial state is hidden.

## 6. Ollama diagnostic behavior

`OllamaModelService` reports:

- `not_configured`
- `not_installed`
- `not_running`
- `model_missing`
- `incompatible`
- `capability_unknown`
- `ready`

Capability is discovered through `/api/show` when available. Explicit configuration overrides
discovery. Unknown capability remains unknown.

`request_options` are passed to Ollama inference requests as additive parameters.

## 7. CLI diagnostics

`uvie doctor` reports:

- Python version.
- Configuration status.
- Allowed roots.
- Tesseract availability.
- Ollama status, model, availability, capability and message.
- Path validation.
- Effective root environment variables.

A missing optional component is not treated as a fatal application failure.

## 8. Resource monitoring

Resource monitoring is on-demand through `check_ram_available()`.

Thresholds:

- Below 1000 MB: critical.
- Below 1500 MB: caution.
- 1500 MB or above: ok.

No continuous monitoring thread is introduced.

## 9. Recovery guidance

- Free memory before heavy PDF or VLM work.
- Configure `models.ollama.model_id` after benchmark and licence review.
- Ensure Ollama is installed and running before VLM analysis.
- Pull a compatible vision model separately.
- Check temporary storage permissions if diagnostics report an error.

## 10. Validation evidence

- `pytest -q` → 838 passed, 3 warnings
- `ruff check src tests` → clean
- `ruff format --check src tests` → 163 files already formatted
- `mypy src` → no issues in 81 source files
- Live Ollama validation:
  - Server reachable.
  - `/api/tags` returned `qwen2.5vl:3b`, `qwen2.5:1.5b-local`, and `qwen2.5:1.5b`.
  - `/api/show` reported `capabilities: ["completion", "vision"]`.
  - Service status: `ready`.
  - Minimal vision inference completed successfully with summary `The image is a solid red color.`
  - Inference duration: 66026 ms.

A later full-suite run failed only because host free RAM fell below 1000 MB; the resource gate
reported `RAM_INSUFFICIENT`. This is an environment condition, not a code defect.

## 11. Known limitations

- `not_installed` cannot be distinguished from "installed but not on PATH."
- `list_models()` and `model_info()` are not independently hardened for every direct caller.
- `is_ready()` performs a network probe on every call.
- No coordinated long-running shutdown hook beyond process exit.
- No automatic model unloading.
- Text capability is availability-only.
- No GUI was added.
- No live concurrency test against Ollama was performed.

## 12. Stop condition

Phase D4 is complete. No deployment, publishing, or next phase was started.
