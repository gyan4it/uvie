# UVIE Benchmark Report Template

This template is populated by `tests/evaluation/report.py` after running the
P14 evaluation suite. A repeatable report must include hardware, model,
runtime, resolution and settings.

## Run Metadata

- Run ID: `{{run_id}}`
- Started (UTC): `{{started_utc}}`
- Completed (UTC): `{{completed_utc}}`
- Suite: `{{suite_name}}`

## Summary

- Total cases: `{{total_cases}}`
- Passed: `{{passed_cases}}`
- Pass rate: `{{pass_rate}}`
- Total latency (ms): `{{total_latency_ms}}`

## Hardware

- Platform: `{{hardware.platform}}`
- Processor: `{{hardware.processor}}`
- Memory (GB): `{{hardware.memory_gb}}`
- Python: `{{python_version}}`

## Model / Runtime Configuration

- VLM adapter: `{{model_adapter}}` (not configured unless benchmarked)
- Model ID: `{{model_id}}` (`CONFIGURE_AFTER_BENCHMARK` until pinned)
- Runtime: `{{runtime}}` (Ollama / Transformers / none)
- Quantisation: `{{quantisation}}` (not set until benchmarked)
- Prompt version: `{{prompt_version}}` (not set until benchmarked)

## Results by Category

{{results_by_category}}

## Detailed Results

{{detailed_results}}

## Metrics Detail

{{metrics_detail}}

## Notes

- Deterministic metrics (colour, layout, pixel) do not require a model.
- Real-model semantic evaluation cases require a configured VLM.
- Thresholds are established from baseline data; see metric tolerances in `tests/evaluation/metrics.py`.
- No model weights or raw benchmark dumps are committed to Git.
