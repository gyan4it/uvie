# 08 — Resource and Performance Policy

**Document:** UVIE 2.2.1 Engineering Correction Specification  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`  
**Target hardware:** Intel i3-1115G4 (2c/4t), Intel UHD (1 GB), 7.8 GB RAM, Windows 11, no GPU.

---

## 1. Memory Budget

| Component | Budget | Notes |
|---|---|---|
| UVIE process (no VLM) | ≤ 500 MB RSS | Python + OpenCV + Pillow + PyMuPDF |
| Ollama process (model loaded) | ~3.2 GB RSS | qwen2.5vl:3b Q4_K_M |
| System overhead | ~1.5 GB | Windows + Explorer + essential services |
| **Total** | **≤ 5.2 GB** | Leaves ~2.7 GB headroom |
| **Hard limit** | **7.8 GB** | Physical RAM; swap causes freeze |

### 1.1 Enforcement

- `ResourceGate.check_ram_available()` must be called before any heavy operation (VLM inference, PDF rasterization, video frame extraction).
- Threshold: free RAM < 1500 MB → refuse heavy operation, return error.
- Threshold: free RAM < 1000 MB → abort all heavy work, clean up immediately.

---

## 2. Image Dimension Limits

| Limit | Value | Config key | Rationale |
|---|---|---|---|
| Max image bytes | 20 MB | `security.max_image_bytes` | Prevents memory exhaustion from huge images |
| Max pixels | 40,000,000 | `security.max_pixels` | ~6324×6324 at 1:1; prevents decompression bomb |
| Max input dimension | 1024 px | `vision.default_max_dimension` | VLM input bound; larger images are downscaled |
| Global analysis dimension | 512 px | `vision.global_analysis_dimension` | CV analysis resolution |
| Tile size | 768 px | `vision.tile_size` | Tile inference resolution |
| Tile overlap | 96 px | `vision.tile_overlap` | Overlap for seamless tiling |
| Max tiles per page | 8 | `vision.max_tiles_per_page` | Bounds VLM calls per page |

---

## 3. Video Frame Limits

| Limit | Value | Config key | Rationale |
|---|---|---|---|
| Max video bytes | 200 MB | `security.max_video_bytes` | Prevents loading huge videos |
| Max video duration | 300 s | `processing.max_video_duration_seconds` | Prevents long-running analysis |
| Max video frames | 48 | `processing.max_video_frames` | Bounds VLM calls |
| Sampling FPS | 1 fps | `processing.video_sampling_fps` | Sparse sampling, not continuous |
| Max concurrent VLM | 1 | `processing.max_concurrent_vlm_requests` | Single worker, CPU-only |

---

## 4. VLM Concurrency (CORRECTED — explicit policy)

### 4.1 Default execution model

- **Sequential by default.** All tool calls are serialized through `ToolRegistry._call_lock`. One request at a time.
- **Single VLM worker.** `max_concurrent_vlm_requests = 1`. Ollama on CPU cannot handle concurrent inference.
- **No background queue.** Requests are processed synchronously. No async task queue.
- **No concurrent VLM calls.** Even if the host (FastAPI threadpool) invokes handlers concurrently, the lock serializes them.

### 4.2 Concurrency limits

| Resource | Limit | Config key | Enforcement |
|---|---|---|---|
| VLM inference | 1 concurrent | `processing.max_concurrent_vlm_requests` | Global lock in ToolRegistry |
| CV workers | 2 | `processing.max_cv_workers` | Not enforced (no pool exists) |
| OCR workers | 1 | `processing.max_ocr_workers` | Not enforced (no pool exists) |
| VLM workers | 1 | `processing.max_vlm_workers` | Global lock |

### 4.3 Concurrency risks

- **No actual worker pools.** `max_cv_workers` and `max_ocr_workers` are config values with no enforcement. CV and OCR run inline on the calling thread.
- **Lock contention.** The global lock blocks all tools during VLM inference (67-106s cold). A long VLM call blocks even simple color extraction.
- **No cancellation.** A blocked tool cannot be cancelled. The caller must wait.
- **No priority.** All requests are FIFO. No priority queue for urgent requests.

### 4.4 Recommended policy for 8 GB CPU-only deployment

1. Keep sequential execution (single worker).
2. Do not implement concurrent VLM inference (CPU cannot handle it).
3. Consider splitting the global lock into per-resource locks (CV lock, VLM lock) to allow CV operations during VLM inference. This is a Phase C optimization, not a Phase A requirement.
4. Document that concurrent requests are serialized, not parallelized.

---

## 5. Timeouts

| Operation | Timeout | Config key | Enforcement |
|---|---|---|---|
| VLM inference | 180 s | `models.ollama.timeout_seconds` | httpx timeout |
| OCR | 60 s | Not configurable (hardcoded) | Per-page |
| PDF page rasterization | 30 s | Not configurable | Per-page |
| PDF total | 600 s | `total_timeout_s` (MCP arg) | Cooperative (checked between pages) |
| HTTP health check | 5 s | Hardcoded | `httpx.get(timeout=5.0)` |

**Gap:** Timeouts are not propagated to subprocess or thread-level operations. A hung OCR or VLM call can exceed the configured timeout.

---

## 6. Cache Policy

### 6.1 VLM result cache

- **Key:** fingerprint of (schema version, prompt version, adapter identity, task, question, options, asset SHA-256, dimensions, media type).
- **Storage:** `~/.uvie/vlm_cache/` (JSON files).
- **Invalidation:** Schema version bump invalidates all entries.
- **Limitation:** Only stores observations without findings/evidence (DEF-015). Most real results are not cached.
- **Target:** Extend to store findings and evidence (Phase B).

### 6.2 OCR cache (Phase 5)

- **Key:** content hash of input image + OCR config version.
- **Storage:** In-memory or file-based.
- **Invalidation:** Version bump.

### 6.3 Cache correctness

- Cache entries must include model identity (digest) to prevent stale results after model update.
- Cache must not store results with `model_inferred` claims (until DEF-015 is fixed).
- Cache must handle corruption gracefully (skip, re-run).

---

## 7. Cleanup Requirements

| Resource | Cleanup mechanism | Gap |
|---|---|---|
| PDF temp rasters | `finally` block in handler | No `atexit` or crash recovery |
| Staging files | `staging_cleanup` config flag | Manual sweep needed |
| Temp store | `temp_retention_minutes` | No automatic sweep |
| Cache files | Manual (no eviction policy) | No LRU or size limit |
| Ollama model | Stays resident (desired) | None |

### 7.1 Target cleanup policy

- `tempfile.TemporaryDirectory()` for all temp file creation (auto-cleanup).
- `atexit.register()` for process-level cleanup.
- Startup sweep of `uvie_pdf_pages/` and staging directories.
- Cache LRU eviction at 1 GB total.
- Temp file retention: 30 minutes (configurable).

---

## 8. CPU-Only Operational Constraints

1. **No GPU acceleration.** All inference is CPU-only. VLM cold start: 67-106s. Warm: 7-14s.
2. **Single VLM worker.** No concurrent inference. Global lock serializes all tool calls.
3. **Bounded parallelism.** `max_cv_workers=2`, `max_ocr_workers=1`, `max_vlm_workers=1`.
4. **No model download.** Models must be pre-installed via Ollama. No automatic download.
5. **No cloud fallback.** All processing is local. No paid APIs.
6. **Memory pressure.** With Ollama model loaded (3.2 GB) + UVIE (0.5 GB) + system (1.5 GB) = 5.2 GB. Only 2.7 GB headroom. Large images or PDFs can cause OOM.

---

## 9. Resource Monitoring

- `uvie diagnose` CLI command produces a redacted diagnostic report including process memory.
- `ResourceGate` provides RAM precheck before heavy operations.
- `get_process_memory()` (observability/tracing.py) reports RSS and VMS.
- No automatic scaling or load balancing.

---

*Document 08 of 10. See `09_MIGRATION_AND_BACKWARD_COMPATIBILITY.md` for migration strategy.*
