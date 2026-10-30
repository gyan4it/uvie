# UVIE Component Specifications

## Version 0.1

## 1. Dependency direction

Use a layered/hexagonal architecture:

`domain <- application <- adapters/infrastructure`

Domain must not import FastAPI, MCP SDKs, Ollama SDKs, OpenCV, FFmpeg
wrappers or Transformers. Infrastructure adapters implement
domain/application ports.

## 2. Core domain objects

### MediaAsset

Fields: - `asset_id`: opaque UUID. - `media_type`: image \| video \|
document. - `source_name`: sanitised display name. - `mime_type`:
detected content type. - `sha256`: content digest, when enabled. -
`width`, `height`: optional. - `duration_ms`: optional. - `created_at`:
UTC timestamp. - `storage_ref`: internal reference, never an
unrestricted public path.

### AnalysisRequest

Fields: - `request_id` - `task` - `asset_ref` - `question` - `options` -
`api_version` - `client_id` (optional, non-sensitive identifier)

### Finding

Fields: - `finding_id` - `category` - `label` - `description` -
`source_type`: vlm \| cv \| ocr \| metadata \| video_sampler -
`confidence`: optional; only if meaningful and supplied/calibrated -
`evidence_refs` - `attributes`

### Evidence

Fields: - `evidence_id` - `kind`: image_region \| video_frame \|
timestamp \| ocr_span \| measurement - `asset_ref` - `coordinates`:
optional - `timestamp_ms`: optional - `text_excerpt`: optional,
bounded - `method` - `limitations`

### AnalysisResult

Fields: - request ID, API version, status, task, summary, findings,
evidence, measurements, limitations, model metadata and timing.

## 3. Ports / interfaces

### VisionModelAdapter

Required methods: - `capabilities() -> ModelCapabilities` -
`health_check() -> AdapterHealth` -
`analyze_image(asset, question, options) -> ModelObservation` - Optional
`analyze_video(...)` - Optional `embed_image(...)` - `close()`

Rules: - Adapter returns provider-neutral domain objects. - Adapter
reports model ID, runtime, prompt version and timing. - Adapter must not
write public API responses directly. - Adapter exceptions are mapped to
stable application errors.

### ImageProcessor

-   Decode and validate image.
-   Apply EXIF orientation.
-   Extract dimensions and metadata.
-   Create bounded model input/crops.
-   Preserve original-to-crop coordinate transform.
-   Return a temporary processing artifact.

### VideoProcessor

-   Probe file and duration.
-   Extract frames under maximum count/FPS/resolution limits.
-   Preserve original timestamps.
-   Generate optional scene-change candidates.
-   Clean up temporary frames.

### ColorAnalyzer

-   Calculate dominant palette.
-   Return RGB, HEX, HSV and pixel proportion/estimated share.
-   Record algorithm, sampling strategy and colour space.
-   Do not label semantic colours ("navy blue") unless using a separate
    naming map.

### LayoutAnalyzer

-   Compute candidate regions, contours, edges and alignment cues.
-   Optionally combine OCR boxes and VLM labels.
-   Distinguish measured geometry from inferred UI semantics.
-   Return coordinate system and source dimensions.

### OCRAdapter

-   Extract text, region boxes and reading order where available.
-   Return language/engine metadata.
-   Preserve uncertain text as uncertain; do not silently correct it.

### TaskRouter

-   Resolve requested task to required capabilities.
-   Select configured adapter by capability and policy.
-   Reject unsupported tasks with a typed error.
-   Do not select a model based only on marketing name.

### ResultNormalizer

-   Map adapter observations into stable `AnalysisResult`.
-   Attach provenance and limitations.
-   Validate response against Pydantic schema.
-   Redact internal paths and sensitive metadata.

## 4. Application services

  -------------------------------------------------------------------------------------
  Service                   Input             Output            Main responsibility
  ------------------------- ----------------- ----------------- -----------------------
  ImageAnalysisService      asset + question  AnalysisResult    Semantic image analysis

  ColorAnalysisService      image asset +     palette result    Deterministic colour
                            options                             extraction

  LayoutAnalysisService     image + options   layout result     Geometry and layout
                                                                cues

  DocumentAnalysisService   document/image    text + regions    OCR and document
                                                                structure

  VideoAnalysisService      video + question  timeline result   Sampling and temporal
                                                                summary

  ImageComparisonService    assets\[\] +      comparison result Difference/similarity
                            method                              

  VisualQAService           asset + question  answer + evidence Grounded visual Q&A
  -------------------------------------------------------------------------------------

## 5. Adapter strategy

### Initial VLM adapter: Ollama

-   Configurable base URL and model identifier.
-   Use supported image-input API.
-   Keep request/response conversion inside adapter.
-   Add timeouts and health checks.
-   Test model capability at startup or explicit diagnostic.
-   Never assume all Ollama models accept images.

### Future VLM adapter: Transformers

-   Isolate processor, model loading and inference.
-   Support device and dtype configuration.
-   Support quantisation only when compatible and tested.
-   Lazy-load model and provide explicit unload.
-   Record model revision and processor revision.

### Future remote adapter

-   Disabled by default.
-   Requires explicit operator configuration and disclosure.
-   Must not be needed by baseline functionality.

## 6. Integration adapters

### MCP server

Initial tool schemas should be small and stable. Use local stdio
transport for OpenCode integration unless the installed client/runtime
requires another supported transport.

Suggested tools:

  ------------------------------------------------------------------------
  Tool                     Required arguments      Result
  ------------------------ ----------------------- -----------------------
  `uvie_analyze_image`     source, question        summary, findings,
                                                   evidence

  `uvie_analyze_video`     source, question,       timeline, findings
                           sampling                

  `uvie_extract_colors`    source, palette_size    colour measurements

  `uvie_analyze_layout`    source                  regions, alignment cues

  `uvie_read_document`     source                  OCR text, regions

  `uvie_compare_images`    sources, method         comparison

  `uvie_visual_question`   source, question        grounded answer
  ------------------------------------------------------------------------

MCP tool descriptions must state input limits and that outputs are
analysis, not guaranteed truth.

### REST API

Initial endpoints: - `GET /v1/health` - `GET /v1/capabilities` -
`POST /v1/images/analyze` - `POST /v1/images/colors` -
`POST /v1/images/layout` - `POST /v1/images/compare` -
`POST /v1/documents/analyze` - `POST /v1/videos/analyze` -
`GET /v1/jobs/{job_id}` (if asynchronous jobs are implemented)

### Python SDK

Provide typed methods: - `client.analyze_image(...)` -
`client.analyze_video(...)` - `client.extract_colors(...)` -
`client.analyze_layout(...)` - `client.read_document(...)` -
`client.compare_images(...)`

SDK is a thin HTTP client or in-process facade; no duplicated inference
logic.

## 7. Video processing specification

Generation 1 video pipeline: 1. Validate extension and file signature.
2. Probe codec, dimensions, FPS and duration. 3. Enforce duration and
file-size policy. 4. Extract a bounded set of frames (uniform sampling
plus optional scene-change sampling). 5. Store original timestamps. 6.
Analyse frames individually or in supported batches. 7. Aggregate
observations into a timeline. 8. Ask the VLM a bounded question over
selected frames. 9. Return frame coverage and sampling limitations.

Do not claim full motion understanding from sparse still frames. Motion
vectors/optical flow may add deterministic motion cues but do not
replace semantic video understanding.

## 8. Colour analysis specification

-   Decode to a defined RGB representation.
-   Handle transparency using a configurable background or alpha-aware
    strategy.
-   Use deterministic palette extraction (e.g. quantisation or
    clustering).
-   Return top-N colours and relative pixel share.
-   Define whether values are computed over all pixels or a sample.
-   Test with generated solid-colour and known palette fixtures.
-   Contrast calculations must specify the colour-space and WCAG formula
    version when used.

## 9. Layout analysis specification

Separate: - pixel geometry: region bounds, edges, alignment and
spacing; - text geometry: OCR boxes and reading order; - semantic
interpretation: button, navigation, card, heading, chart, etc.; - design
critique: inferred recommendations.

A screenshot layout report should cite region IDs and coordinates. It
must not invent DOM structure from pixels. If source HTML/CSS is
available, a separate code-aware analysis may compare rendered
screenshot with source.

## 10. Visual evidence and grounding

Every substantive finding should ideally reference one or more evidence
items. For image evidence, use original-image pixel coordinates. For
video evidence, include frame timestamp and coordinates. If the VLM
provides no grounding, mark the finding as ungrounded semantic
interpretation rather than fabricating a box.

## 11. Error taxonomy

Stable codes: - `MEDIA_UNSUPPORTED` - `MEDIA_INVALID` -
`MEDIA_TOO_LARGE` - `MEDIA_LIMIT_EXCEEDED` - `PATH_NOT_ALLOWED` -
`ADAPTER_UNAVAILABLE` - `MODEL_NOT_CONFIGURED` - `MODEL_TIMEOUT` -
`MODEL_OUT_OF_MEMORY` - `TASK_UNSUPPORTED` - `OUTPUT_SCHEMA_INVALID` -
`PROCESSING_FAILED` - `RATE_LIMITED` - `INTERNAL_ERROR`

Each error includes `retryable` and a safe message. Internal stack
traces remain in protected logs only.

## 12. Configuration example

``` yaml
service:
  host: "127.0.0.1"
  port: 8765
  log_level: "INFO"

security:
  allowed_input_roots:
    - "C:/UVIE/workspace"
  allow_remote_urls: false
  max_image_bytes: 20000000
  max_video_bytes: 200000000
  max_pixels: 40000000

processing:
  max_concurrent_vlm_requests: 1
  max_video_duration_seconds: 300
  max_video_frames: 48
  video_sampling_fps: 1
  temp_retention_minutes: 30

models:
  default_vision_adapter: "ollama"
  ollama:
    base_url: "http://127.0.0.1:11434"
    model_id: "CONFIGURE_AFTER_BENCHMARK"
    timeout_seconds: 180
```

Never commit personal paths, tokens or secrets. The sample model ID is
deliberately a configuration placeholder.
