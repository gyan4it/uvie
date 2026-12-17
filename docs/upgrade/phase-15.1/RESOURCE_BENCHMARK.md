# Resource Benchmark (Phase 15.1)

## Environment
- CPU: Intel64 (i3-class), 8 GB RAM
- Python: 3.12.10
- Image: SET-3 page 1 (1530×2520 PNG, 409 KB)

## Measured operations

| Operation | Elapsed (ms) | RSS before (MB) | RSS after (MB) | Status |
|---|---:|---:|---:|---|
| Image quality | 914.17 | 72.34 | 74.74 | ok |
| Layout geometry | 199.14 | 74.74 | 75.70 | ok |
| OCR (Tesseract) | 1930.01 | 75.70 | 76.66 | ok |
| PDF ingestion (14 pages) | 243.29 | 76.66 | 80.12 | ok |
| Tiling (1530×2520) | 0.04 | 80.12 | 80.12 | ok |
| Image comparison (SSIM) | 116.17 | 80.12 | 79.78 | ok |
| VLM (0.25× image) | 102668.29 | 57.33 | 40.86 | ok |

## Observations
- OCR is the slowest deterministic step (~1.9s per page).
- Layout geometry is fast (~0.2s).
- VLM is ~100× slower than deterministic steps; adaptive tiling/resolution is essential.
- Memory stays under 100 MB for deterministic operations (excluding Ollama process).
- Ollama VLM process memory is separate and not measured here.

## Recommendations
- Use deterministic CV/OCR first; invoke VLM only on cropped regions.
- Keep VLM worker count at 1.
- Process pages sequentially on this hardware.