# UVIE 2.2.1 — Phase D3: Ollama and Local Model Configuration Engineering

## 1. Purpose

Phase D3 makes local Ollama model configuration, runtime detection, capability validation, lifecycle
handling, and diagnostics predictable while preserving UVIE's local-first design.

No paid API, cloud inference service, GPU, or subscription is required.

## 2. Configuration schema

`OllamaConfig` now supports:

- `base_url`: validated HTTP/HTTPS URL.
- `model_id`: configured vision model.
- `text_model_id`: configured text model.
- `timeout_seconds`: request timeout.
- `connection_timeout_seconds`: connection timeout.
- `retries`: retry count, clamped to 0–3 by VIRL.
- `vision_capability`: `unknown`, `supported`, or `unsupported`.
- `request_options`: optional model-specific parameters.

Environment overrides use the existing `UVIE_MODELS__OLLAMA__*` convention.

Example:

```yaml
models:
  default_vision_adapter: ollama
  ollama:
    base_url: "http://127.0.0.1:11434"
    model_id: "qwen2.5-vl:3b"
    text_model_id: "qwen2.5-vl:3b"
    timeout_seconds: 180
    connection_timeout_seconds: 10
    retries: 1
    vision_capability: "unknown"
    request_options: {}
```

## 3. Runtime detection statuses

`OllamaModelService.probe()` returns one of:

- `not_configured`
- `not_installed`
- `not_running`
- `model_missing`
- `incompatible`
- `capability_unknown`
- `ready`

It distinguishes Ollama absence, server unavailability, missing model, unsupported capability and
unverified capability. Unknown capability remains unknown rather than being treated as supported.

## 4. Capability validation

- Capability is discovered through `/api/show` when available.
- Explicit `vision_capability` configuration overrides discovery.
- `check_model()` provides bounded diagnostics without downloading a model.
- No model is downloaded automatically.

## 5. Resource-aware model management

- One shared Ollama HTTP client is owned by `OllamaModelService`.
- `OllamaAdapter` shares that client and does not close it.
- Startup does not block on model availability checks.
- Availability checks are on-demand.
- Existing PDF, image, VLM and resource gates remain unchanged.
- No duplicate model initialization or automatic model switching is performed.

## 6. Lifecycle and diagnostics

- `probe()` performs installation, server, model and capability checks.
- `diagnose()` is an alias for `probe()`.
- `is_ready()` performs an on-demand readiness check.
- `close()` releases only the client owned by the service.
- Diagnostics report status, model availability, capability, model list and bounded memory status.
- Base URL and model ID are not logged as secrets by the tracing layer.

## 7. CLI diagnostics

`uvie doctor` now reports:

- `ollama`
- `ollama_model`
- `ollama_model_available`
- `ollama_vision_capability`
- `ollama_message`

The command uses a bounded connection timeout and does not download models.

## 8. Testing

Focused tests:

- `tests/unit/test_ollama_model_service.py` (17 tests)
- `tests/unit/test_ollama_adapter.py`
- `tests/unit/test_config.py`

Covered behavior:

- Configuration validation.
- Invalid Ollama URL.
- Not configured.
- Not installed.
- Server unavailable.
- Model missing.
- Incompatible capability.
- Unknown capability.
- Ready status.
- Configured capability override.
- Timeout.
- Malformed response.
- Concurrent probes.
- Graceful shutdown.
- Resource/memory reporting.

## 9. Live Ollama validation status

No live Ollama server or model was required for Phase D3. All tests use mocked HTTP transports.
Live validation remains an explicit future step.

## 10. Limitations

- Capability discovery depends on the installed Ollama version's `/api/show` response.
- Text-model capability is reported as availability only; no text-generation workflow is added in this phase.
- No model download, selection, or automatic switching is performed.
- No GUI was added.
- The service does not maintain a persistent model cache beyond the adapter's existing digest cache.
- Resource pressure is reported but does not automatically unload models.
