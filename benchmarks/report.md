# UVIE Benchmark Report — uvie-benchmark

Run ID: e2df0757-e083-4e94-9192-b6115b7e69a2
Started (UTC): 2026-12-11T14:56:08.877242+00:00
Completed (UTC): 2026-12-11T14:56:08.954616+00:00

## Summary

- Total cases: 8
- Passed: 8
- Pass rate: 100.0%
- Total latency (ms): 17.60

## Hardware

- platform: Windows-11-10.0.26300-SP0
- processor: Intel64 Family 6 Model 140 Stepping 1, GenuineIntel
- memory_gb: 7.7
- Python: 3.12.10

## Results by Category

### cache

- Cases: 1
- Passed: 1
- Pass rate: 100.0%

### job

- Cases: 1
- Passed: 1
- Pass rate: 100.0%

### layout

- Cases: 1
- Passed: 1
- Pass rate: 100.0%

### pdf

- Cases: 1
- Passed: 1
- Pass rate: 100.0%

### performance

- Cases: 1
- Passed: 1
- Pass rate: 100.0%

### pixel

- Cases: 2
- Passed: 2
- Pass rate: 100.0%

### quality

- Cases: 1
- Passed: 1
- Pass rate: 100.0%

## Detailed Results

| Case ID | Name | Category | Passed | Latency (ms) | Requires Model | Error |
|---------|------|----------|--------|--------------|----------------|-------|
| bench-layout-clean | Clean digital page layout | layout | True | 0.03 | False |  |
| bench-pixel-blank | Blank page pixel count | pixel | True | 0.00 | False |  |
| bench-tiling-large | Large image tiling | performance | True | 0.00 | False |  |
| bench-quality-noisy | Noisy image quality | quality | True | 6.01 | False |  |
| bench-compare-identical | Identical image comparison | pixel | True | 0.01 | False |  |
| bench-pdf-digital | Digital PDF ingestion | pdf | True | 6.46 | False |  |
| bench-cache-hit | Cache hit | cache | True | 1.39 | False |  |
| bench-job-create | Job creation | job | True | 3.70 | False |  |

## Metrics Detail

### bench-layout-clean — Clean digital page layout

```json
{
  "pass": true,
  "iou_threshold": 0.5,
  "per_box": [
    {
      "expected": [
        20,
        20,
        80,
        80
      ],
      "matched": [
        20,
        20,
        81,
        81
      ],
      "iou": 0.9675,
      "pass": true
    },
    {
      "expected": [
        120,
        120,
        180,
        180
      ],
      "matched": [
        120,
        120,
        181,
        181
      ],
      "iou": 0.9675,
      "pass": true
    }
  ],
  "mean_iou": 0.9675
}
```

### bench-pixel-blank — Blank page pixel count

```json
{
  "pass": true,
  "actual": 0,
  "expected": 0
}
```

### bench-tiling-large — Large image tiling

```json
{
  "pass": true,
  "tile_count": 8
}
```

### bench-quality-noisy — Noisy image quality

```json
{
  "pass": true,
  "contrast": 49.32
}
```

### bench-compare-identical — Identical image comparison

```json
{
  "pass": true,
  "actual_ratio": 1.0,
  "expected_ratio": 1.0,
  "error": 0.0,
  "tolerance": 0.01
}
```

### bench-pdf-digital — Digital PDF ingestion

```json
{
  "pass": true,
  "page_count": 1
}
```

### bench-cache-hit — Cache hit

```json
{
  "pass": true,
  "cache_hit": true
}
```

### bench-job-create — Job creation

```json
{
  "pass": true,
  "completed": 3
}
```

## Notes

- Deterministic metrics (colour, layout, pixel) do not require a model.
- Real-model semantic evaluation cases are skipped when no VLM is configured.
- Thresholds are established from baseline data; see individual metric tolerances.
