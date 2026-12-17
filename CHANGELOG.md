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
- OpenCode + Big Pickle integration (P13): UVIE configured as a local
  stdio MCP server in OpenCode (`opencode.jsonc`, server name `uvie`);
  repository-level agent instructions added to `AGENTS.md` covering when
  to call UVIE, media path rules, result interpretation, and limitations.
  MCP tool discovery and invocation verified over stdio (7 tools);
  deterministic `uvie_extract_colors` call tested end-to-end.
- Evaluation and performance (P14): Evaluation harness under
  `src/uvie/evaluation/` — deterministic metrics (colour accuracy via RGB
  distance, layout box IoU, pixel count, aspect ratio), evaluation runner
  with skip-model support, Markdown/JSON report generation, and latency +
  peak-RAM measurement. Seven deterministic metric tests added under
  `tests/evaluation/`. Versioned fixture manifest at
  `tests/fixtures/MANIFEST.md`. Benchmark report template at
  `benchmarks/report_template.md`. Real-model semantic evaluation requires
  a configured VLM (`UVIE_OLLAMA_MODEL_ID`).
- Security and release (P15): Security review and hardening (additional
  path validation tests for device/UNC/empty/outside-root paths);
  model/runtime/licence manifest at `docs/MANIFEST.md`;
  known limitations at `docs/LIMITATIONS.md`;
  installation guide at `docs/INSTALL.md`;
  troubleshooting guide at `docs/TROUBLESHOOTING.md`;
  release notes at `docs/RELEASE_NOTES.md`;
  supported file formats and limits documented in `docs/INSTALL.md` §10.
- Generation 2 research (UVIE-RP-01): Custom VLM feasibility study at
  `research/experiments/UVIE-RP-01-feasibility.md` — identifies Generation
  1 underperforming task areas, benchmark and data plan, candidate vision
  encoder/language backbone comparison (licence, compute, compatibility),
  and recommends adapting an existing pretrained VLM behind
  `VisionModelAdapter` rather than training from scratch (ADR-004).
  No training until data and compute plan is approved.
- Generation 2 research (UVIE-RP-02): Encoder and alignment experiments
  at `research/experiments/UVIE-RP-02-encoder-alignment.md` — experiment
  matrix (RP-02-A through RP-02-D), encoder/backbone/projector candidates,
  token strategy, resolution, freezing schedules, alignment loss, and
  reproducibility record template. No training runs; controlled probes
  only until explicit approval.
- Generation 2 research (UVIE-RP-03): Dataset and fine-tuning pipeline
  at `research/experiments/UVIE-RP-03-dataset-finetune.md` — data manifest
  schema, dedup/quality filters, train/val/test splits, contamination
  checks, training config, checkpoint management, licence compliance, and
  16 GB workstation compute constraints. No dataset acquisition or
  fine-tuning runs; pipeline design only until explicit approval.
- Generation 2 research (UVIE-RP-04): Specialised UVIE VLM Prototype
  at `research/experiments/UVIE-RP-04-vlm-prototype.md` — training
  protocol (projector/alignment layers only, encoder+backbone frozen),
  evaluation protocol vs Generation 1 baseline, model card template,
  adapter interface compliance, training/evaluation artifacts, and gate
  conditions. No training runs performed; protocol documentation only
  until explicit approval.

### Changed

- Moved root `0*_*.md` documents into `uvie/docs/`.
- VLM model installed and configured: `qwen2.5vl:3b` (Qwen2.5-VL 3B, 3.2 GB)
  via Ollama — verified working on this workstation (8 GB RAM, Intel UHD
  integrated GPU, CPU inference ~5.4s per image). `UVIE_MODELS__OLLAMA__MODEL_ID`
  set from `CONFIGURE_AFTER_BENCHMARK` to `qwen2.5vl:3b` in `.env`.
- MCP server `build_default_server()` now reads model ID and allowed roots
  from config (`load_config()`) instead of hardcoding values.
- Config loader `_coerce()` now supports JSON-encoded list/dict values for
  nested env overrides (e.g. `UVIE_SECURITY__ALLOWED_INPUT_ROOTS='["a","b"]'`).

### Open decisions

- Which compact VLM to pin: **Qwen2.5-VL 3B** (installed, verified working).
- Which OCR engine to adopt after licence review and local benchmarking.
- Fine-tuning cannot be performed on this workstation (8 GB RAM, integrated
  GPU); requires dedicated GPU + 16+ GB RAM on a separate machine.

