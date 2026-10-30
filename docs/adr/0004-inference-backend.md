# ADR-0004: Inference backend

## Status

Proposed

## Decision

Ollama is the initial VLM adapter candidate, not a required architectural dependency. A Transformers adapter may be added after baseline. The `VisionModelAdapter` port is provider-neutral; application services never import vendor SDKs directly. No model is silently selected or downloaded; the model ID is a configuration placeholder (`CONFIGURE_AFTER_BENCHMARK`).

## Rationale

ADR-005 (model adapters are replaceable) and ADR-004 (Generation 1 uses pretrained models) require a pluggable inference backend. Ollama is an optional inference backend per the model strategy (§6). The dev machine has Ollama installed, but no model is pulled without licence review and explicit configuration.

## Consequences

- Ollama adapter is tested behind `VisionModelAdapter` with fakes; real-model tests are opt-in (`-m real_model`).
- Model metadata (adapter, model_id, runtime, prompt version, timing) is reported in results.
- No silent external network calls; remote adapters are disabled by default.

## Open choice

Which compact VLM (e.g. Qwen2.5-VL 3B) to pin after benchmarking memory, latency and licence on the 16 GB workstation.
