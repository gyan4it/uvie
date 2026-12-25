# UVIE Release Notes

Version: 2.2.1 (pre-release baseline)
Date: 2026-10-30

## 1. About this release

UVIE (Universal Vision Intelligence Engine) is a local-first, model-agnostic
visual-intelligence service that exposes image, video and visual-analysis
capabilities to external AI agents through MCP, REST and a Python SDK.
Generation 1 uses pretrained VLM adapters (initially Ollama); custom VLM
research is a Generation 2 track.

This is a pre-release baseline (v0.1.0). Generation 1 implementation
(phases P00–P14) is complete. P15 (security and release) is in progress.

## 2. What's new in v0.1.0

### P00–P12 (completed previously)

- Domain layer: MediaAsset, AnalysisRequest, Finding, Evidence,
  AnalysisResult, BoundingBox, ModelObservation, ModelMetadata, stable
  error taxonomy, adapter ports, Pydantic boundary schemas.
- Application config loader: YAML with `UVIE__`-prefixed environment
  overrides.
- Contract tests: schema round-trip validation and error-taxonomy tests.
- Secure media pipeline: Pillow image processor with EXIF orientation,
  media validator with content sniffing, path validator with allowed
  roots and traversal rejection, temp store with retention and cleanup.
- VLM adapter and image Q&A: Ollama adapter, task router, result
  normalizer, image analysis service.
- Deterministic colour analysis: Pillow median-cut colour analyzer
  (RGB/HEX/HSV, pixel share, alpha compositing).
- OCR and document extraction: Tesseract OCR adapter with lazy import
  and graceful degradation.
- Layout and spatial analysis: OpenCV contour-based layout analyzer.
- Video probe and frame sampling: OpenCV VideoCapture video processor.
- Visual reasoning orchestration: capability coordination, prompt
  injection prevention, evidence aggregation.
- MCP server: 7 approved tools over stdio using the official MCP Python
  SDK.
- REST API and Python SDK: FastAPI routes, app factory, SDK client
  (in-process + HTTP).

### P13: OpenCode + Big Pickle integration (this release)

- UVIE configured as a local stdio MCP server in OpenCode
  (`opencode.jsonc`, server name `uvie`).
- Repository-level agent instructions added to `AGENTS.md` covering when
  to call UVIE, media path rules, result interpretation, and limitations.
- MCP tool discovery and invocation verified over stdio (all 7 tools).
- Deterministic `uvie_extract_colors` call tested end-to-end via MCP stdio.

### P14: Evaluation and performance (this release)

- Evaluation harness under `src/uvie/evaluation/`:
  - Deterministic metrics: colour accuracy (RGB distance), layout box
    IoU, pixel count, aspect ratio.
  - Evaluation runner with skip-model support for real-model cases.
  - Markdown and JSON benchmark report generation.
  - Latency timer and peak-RAM measurement utilities.
- Seven deterministic metric tests under `tests/evaluation/`.
- Versioned fixture manifest at `tests/fixtures/MANIFEST.md`.
- Benchmark report template at `benchmarks/report_template.md`.

### P15: Security and release (this release)

- Security review: path validation, temp file cleanup, error taxonomy,
  loopback binding, no raw media in logs.
- Additional security tests: device path rejection, UNC path rejection,
  empty path rejection, path-outside-root rejection, relative path
  handling.
- Model/runtime/licence manifest at `docs/MANIFEST.md`.
- Known limitations documentation at `docs/LIMITATIONS.md`.
- Installation guide at `docs/INSTALL.md`.
- Troubleshooting guide at `docs/TROUBLESHOOTING.md`.
- Release notes (this document).

## 3. Supported file formats and limits

| Category | Limit | Default |
|----------|-------|---------|
| Max image bytes | File size | 20 MB |
| Max video bytes | File size | 200 MB |
| Max pixels | Image resolution | 40,000,000 |
| Max video duration | Seconds | 300 |
| Max video frames | Count | 48 |
| Max concurrent VLM requests | Count | 1 |
| Temp retention | Minutes | 30 |

Image formats: PNG, JPEG, BMP, WebP, TIFF (validated by content
signature, not extension alone).

Video formats: Whatever OpenCV VideoCapture can decode on the host
system.

## 4. MCP tools

| Tool | Purpose | Required args |
|------|---------|---------------|
| `uvie_analyze_image` | Semantic image analysis | `source`, `question` |
| `uvie_extract_colors` | Deterministic colour palette | `source` |
| `uvie_read_document` | OCR text and region boxes | `source` |
| `uvie_analyze_video` | Video probe + sampled-frame Q&A | `source`, `question` |
| `uvie_visual_question` | Grounded visual Q&A | `source`, `question` |
| `uvie_analyze_layout` | Deterministic layout cues | `source` |
| `uvie_compare_images` | Image comparison | `sources`, `method` |

## 5. Known limitations

See `docs/LIMITATIONS.md` for the full list. Key limitations:

- No VLM is pinned (`UVIE_OLLAMA_MODEL_ID=CONFIGURE_AFTER_BENCHMARK`);
  semantic image/video analysis returns `MODEL_NOT_CONFIGURED` until a
  model is configured and approved.
- Big Pickle is text-only — UVIE does not give it native vision.
- Sparse video frame sampling is not continuous perception.
- Deterministic tools work without a model; semantic tools require a VLM.
- Python 3.14+ is not supported by the pinned baseline.

## 6. Security

- Local-first by default: REST binds to `127.0.0.1`, no arbitrary URL
  fetching, no silent external network calls.
- Media access restricted to configured allowed input roots.
- Path traversal, device paths, and UNC paths are rejected.
- Media contents are never written to application logs.
- Temporary files are cleaned up after success and failure.
- No model weights, datasets, or secrets are committed to Git.

See `docs/SECURITY.md` for the full security posture.

## 7. Upgrade notes

This is the first pre-release baseline (v0.1.0). There are no prior
releases to upgrade from. Public interfaces (MCP tool names, JSON fields,
REST endpoints) are versioned and subject to change before v1.0.0.

## 8. Next steps (P15 release checklist)

- [x] Version and changelog set
- [x] Unit/integration/contract tests pass (136 passed)
- [x] OpenCode + Big Pickle integration smoke test passes
- [ ] Supported file formats and limits documented (docs/INSTALL.md §10)
- [ ] Model/runtime/licence manifest complete (docs/MANIFEST.md)
- [ ] No model files or private data in release package
- [ ] Security review complete
- [ ] Memory/latency benchmark published (P14 benchmark report)
- [ ] Known limitations documented (docs/LIMITATIONS.md)
- [ ] Clean Windows install tested
- [ ] Rollback and troubleshooting instructions available (docs/TROUBLESHOOTING.md)

## 9. Licence

MIT License. See LICENSE.
