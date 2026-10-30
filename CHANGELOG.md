# Changelog

All notable changes to UVIE will be documented in this file.

The format is based on Keep a Changelog, and this project adheres to
Semantic Versioning.

## [Unreleased]

### Added

- Domain layer under `src/uvie/domain/`: enums, models (MediaAsset,
  AnalysisRequest, Finding, Evidence, AnalysisResult, BoundingBox,
  ModelObservation, ModelMetadata), stable error taxonomy, adapter ports
  (VisionModelAdapter, ImageProcessor, VideoProcessor, ColorAnalyzer,
  LayoutAnalyzer, OCRAdapter, TaskRouter, ResultNormalizer), Pydantic
  boundary schemas (AnalyzeRequest, AnalyzeResponse, ErrorResponse) and
  configuration schema (UvieConfig).
- Application config loader: YAML file with `UVIE__`-prefixed environment
  overrides (P02).
- Contract tests: schema round-trip validation and error-taxonomy tests.
- Unit tests: domain model construction and config loading.
- Resolved Python version open decision: `requires-python = ">=3.11"`
  (dev environment validated on 3.14.7).

### Added (P03–P12, P09)

- Secure media pipeline (P03/P04): Pillow image processor with EXIF
  orientation, metadata and bounded model input; media validator with
  content sniffing, extension-mismatch rejection and pixel/file limits;
  security path validator with allowed roots, traversal rejection and
  default-deny; temp store with retention and cleanup.
- VLM adapter and image Q&A (P04/P05): Ollama adapter implementing
  VisionModelAdapter, default task router, result normalizer, image
  analysis service; fake-adapter unit tests.
- Deterministic colour analysis (P05/P06): Pillow median-cut colour
  analyzer (RGB/HEX/HSV, pixel share, alpha compositing), color analysis
  service.
- OCR and document extraction (P06/P07): Tesseract OCR adapter with lazy
  import and graceful degradation, document analysis service.
- Layout and spatial analysis (P07/P08): OpenCV contour-based layout
  analyzer (regions, alignment groups, spacing stats), layout analysis
  service.
- Video probe and frame sampling (P08/P09): OpenCV VideoCapture video
  processor (probe, bounded timestamped frame extraction, temp file
  cleanup), video analysis service; no ffmpeg dependency.
- Visual reasoning orchestration (P09): Visual reasoning orchestrator
  coordinating color/OCR/layout/video/VLM capabilities; prompt-injection
  prevention; evidence aggregation separating measured facts, extracted
  text and model interpretation.
- MCP server (P10): UvieMCPServer exposing 7 approved tools over stdio
  using the official MCP Python SDK; cli entry point (`uvie.cli:main`);
  tool registry with safe error mapping.
- REST API and Python SDK (P11/P12): FastAPI routes for all 7 tools plus
  health; app factory with service injection; path validation on every
  request; Python SDK client with in-process and HTTP (httpx) modes.

### Changed

- Moved root `0*_*.md` documents into `uvie/docs/`.

## [0.1.0] - P01 Requirements and Architecture Traceability

### Added

- `docs/requirements_traceability.csv`: requirement → component → API/tool → test → phase mapping for all SRS requirements.
- ADR-0002: Python version (3.11/3.12 target; dev machine runs 3.14.7).
- ADR-0003: MCP SDK (official Python MCP SDK, stdio transport).
- ADR-0004: Inference backend (Ollama initial candidate, not required dependency).
- ADR-0005: OCR engine (replaceable OCRAdapter port; no engine selected).
- ADR-0006: Storage policy (private temp dir, configurable retention, cleanup after success/failure).
- ADR-0007: Video policy (ffprobe/ffmpeg via argument arrays, bounded frame extraction).

### Open decisions

- Validate Python 3.14.7 or require managed 3.11/3.12 installation.
- Which compact VLM to pin (e.g. Qwen2.5-VL 3B) after memory/latency/licence benchmarking.
- Which OCR engine to adopt after licence review and local benchmarking.
- Which model ID to configure (currently `CONFIGURE_AFTER_BENCHMARK`).

