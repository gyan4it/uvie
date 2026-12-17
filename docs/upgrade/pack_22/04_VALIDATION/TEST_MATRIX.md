# UVIE 2.2 Test Matrix

| Test area | Required cases |
|---|---|
| Ollama availability | reachable, unavailable, model missing |
| Response parsing | valid text, valid JSON, None, empty, whitespace, truncated, malformed |
| Transport | connection error, HTTP error, timeout, cancellation |
| Model result | normal, long, refusal/unsupported, no claims |
| Schema | valid claim, missing fields, invalid enum, invalid coordinates, oversized output |
| Provenance | correct page, crop, hash, model digest, prompt version |
| Fusion | supported, contradicted, ambiguous, VLM-only |
| Fallback | Ollama down while PDF-native extraction succeeds |
| Tiling | explicit tiles, policy-selected crop, disabled path, invalid crop |
| Cache | key changes on image/model/prompt/options; stale entry not reused |
| Resource | UVIE process and Ollama process measured separately |
| Compatibility | CLI/API/MCP/SDK contract tests |
| Regression | all existing UVIE 2.0 tests and six historical cases where assets exist |

Use mocked Ollama tests for deterministic failure-state coverage and opt-in real-model tests for actual inference. Clearly distinguish the two.
