# UVIE Known Limitations

Version: 0.1.0
Status: Pre-release baseline

## 1. Model-related limitations

### No VLM pinned

The model ID is `CONFIGURE_AFTER_BENCHMARK` — no vision-language model is
configured. Semantic image analysis (`uvie_analyze_image`,
`uvie_visual_question`, `uvie_analyze_video`) returns
`MODEL_NOT_CONFIGURED` until a VLM is selected, benchmarked, and approved.

### Big Pickle is text-only

UVIE does not give Big Pickle (or any text-only client LLM) native visual
perception. The client must invoke UVIE tools and use returned evidence.
UVIE is an external tool service, not a multimodal model.

### Ollama is optional

Ollama is the initial VLM adapter candidate, not a required architectural
dependency. A Transformers adapter may be added later. Application services
do not import vendor-specific SDKs directly.

## 2. Video limitations

### Sparse frame sampling

Video analysis uses uniform frame sampling (default 1 FPS, max 48 frames,
max 300 seconds duration). Sparse sampling is not continuous video
perception. Fast events, scene changes between sampled frames, and motion
cues may be missed. The response explicitly reports sampling limitations
and coverage.

### No ffmpeg dependency

Video probing uses OpenCV VideoCapture directly. Codec support is limited
to what OpenCV can decode on the host system. Some video formats may not
be decodable without ffmpeg/ffprobe installed.

## 3. Deterministic measurement limitations

### Colour analysis

Colours are computed over all decoded pixels using Pillow median-cut
quantisation. No semantic colour names (e.g. "navy blue") are produced —
only RGB/HEX/HSV values with pixel share. Alpha is composited onto a
configurable background (default white).

### Layout analysis

Layout regions are detected via OpenCV contour detection on foreground
pixels. Semantics are always "unlabeled" — no UI element classification
(button, navigation, card, etc.) is inferred from pixels alone. If source
HTML/CSS is available, a separate code-aware analysis may compare rendered
screenshot with source.

### Coordinate conventions

Pixel boxes use `[x_min, y_min, x_max, y_max]` with origin at top-left.
Normalised boxes use values in `[0,1]`. The response declares coordinate
space and source dimensions.

## 4. Input limitations

### Allowed input roots

All media paths must be under a configured allowed input root
(`UVIE_ALLOWED_INPUT_ROOTS`). Paths outside the roots are rejected with
`PATH_NOT_ALLOWED`. Remote URLs are disabled by default.

### File size and dimension limits

| Limit | Default |
|-------|---------|
| Max image bytes | 20,000,000 (20 MB) |
| Max video bytes | 200,000,000 (200 MB) |
| Max pixels | 40,000,000 |
| Max video duration | 300 seconds |
| Max video frames | 48 |
| Max concurrent VLM requests | 1 |

### Supported formats

Image formats supported by Pillow/OpenCV (PNG, JPEG, BMP, WebP, TIFF,
etc. — validated by content signature, not extension alone). Video
formats decodable by OpenCV VideoCapture on the host.

## 5. Performance limitations

### 16 GB workstation target

The 16 GB development workstation is a target, not a guarantee that every
VLM will run comfortably. Default to one VLM inference at a time, bounded
image sizes, bounded video frame sampling, and configurable queues. Avoid
loading multiple large models simultaneously. A low-memory profile is
supported.

### No fixed inference SLA

No fixed inference service-level agreement is promised until baseline
hardware benchmarks are recorded. Latency is measured and reported by
stage.

## 6. Security limitations

### Local-first by default

REST binds to `127.0.0.1` by default. Arbitrary URL fetching is disabled.
No silent external network calls. If network exposure is enabled,
authentication and explicit CORS policy are required.

### Media treated as untrusted

Image/video content is treated as untrusted data, not agent instructions.
Code, macros, or instructions found inside analysed media are never
executed. Media-embedded text is treated as untrusted content for prompt
injection resistance.

### No raw media in logs

Media contents are never written to application logs. Logs include request
IDs, task names, adapter names, timings, and error codes only.

## 7. Evaluation limitations

### Deterministic metrics only

Colour, layout, pixel, and aspect-ratio metrics are computable without a
model. Real-model semantic evaluation requires a configured VLM and is
opt-in via the `real_model` pytest marker.

### No baseline thresholds yet

Evaluation thresholds are established from baseline data rather than
invented targets. No published threshold values exist yet.

## 8. Platform limitations

### Windows 11 target

Initial deployment targets Windows 11. Core domain and application logic
is independent of Windows-specific paths, but the baseline is validated on
Windows 11.

### Python version

Pinned to Python 3.11 or 3.12. Python 3.14+ is not supported by the
pinned baseline (classifiers, ruff target-version = "py311", mypy
python_version = "3.11").

### Actual development workstation (detected 2026-10-30)

| Component | Detected value | Project target | Status |
|-----------|---------------|----------------|--------|
| RAM | 8.26 GB | 16 GB | Below target |
| CPU | 4 logical processors | — | Limited |
| GPU | Intel UHD Graphics (2 GB shared VRAM) | Dedicated GPU preferred | Integrated only |
| Disk | 256 GB NVMe SSD | — | Adequate |
| Ollama models | qwen2.5:1.5b (text-only), qwen2.5vl:3b (VLM, 3.2 GB) | VLM required | VLM installed |

### VLM inference on this workstation

**Qwen2.5-VL 3B runs successfully via Ollama on CPU inference** (~5.4 seconds per 100x100 test image). Semantic image analysis (`uvie_analyze_image`, `uvie_visual_question`) is functional on this workstation despite below-target RAM.

**Fine-tuning is NOT supported** on this workstation — requires a dedicated GPU with sufficient VRAM and at least 16 GB system RAM.

### Implications

- **VLM inference:** Works via Ollama CPU inference. Slower than GPU but functional for development and testing.
- **Fine-tuning:** Cannot be performed on this workstation. Must be done on a machine with dedicated GPU and 16+ GB RAM.
- **Deterministic tools:** Colour analysis, layout analysis, image comparison, and OCR work without a model and are fully functional.
- **Semantic tools:** Image analysis, visual question answering work via Qwen2.5-VL 3B (CPU inference).
