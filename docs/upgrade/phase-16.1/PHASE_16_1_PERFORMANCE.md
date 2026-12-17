# Phase 16.1 — Performance

Measured on workstation (8 GB RAM, Intel UHD integrated GPU, CPU inference).

| Operation | Input | Elapsed |
|---|---|---|
| `uvie_analyze_image` (unified) | 200x200 solid PNG | ~2.5 s (incl. VLM ~2.5s) |
| `uvie_perceive` (unified) | 200x200 solid PNG | ~2.5 s |
| Deterministic ops (layout+quality+OCR+tiling) | 200x200 | <50 ms (excl. VLM) |

## Resource usage
- One VLM worker (max_concurrent_vlm_requests=1).
- Sequential heavy operations (no concurrency).
- Tiling capped at max_tiles=8.
- Image buffers released after use (PIL context managers).
- No unbounded queues or concurrent model loading.

## Memory
- Peak RSS for deterministic ops stays under ~100 MB (consistent with Phase 15.1 baseline).
- VLM inference dominates runtime (~2.5s on 0.25x page equivalent).
