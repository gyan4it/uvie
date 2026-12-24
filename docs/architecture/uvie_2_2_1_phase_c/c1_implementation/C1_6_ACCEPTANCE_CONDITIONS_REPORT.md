# C1.6 — Acceptance Conditions Report

## 1. Fusion compatibility

Existing consumers remain compatible:

- `DefaultVisualReasoningOrchestrator.reason()` calls `EvidenceFusion().fuse(...).to_dict()` and uses the
  resulting dictionary keys unchanged.
- `DefaultVisualReasoningOrchestrator.reason_perception()` calls the same fusion path.
- C1.6 adds `indeterminate` to `FusedEvidence` and `to_dict()` as an additive field.
- Typed compatibility is explicit through `to_legacy_dict()`, `to_typed()` and `from_legacy_dict()`.
- Round-trip verification passed in `test_c1_6_typed_fusion_compatibility.py` and in the real
  integration probe (`REAL_INTEGRATION_OK`).

Result: **PASS**.

## 2. Real integration

All six workflows were traced through actual application services, not mocked orchestrator returns:

- Image: `ImageAnalysisService.analyze()` with a real `DefaultResultNormalizer`.
- Document: `DocumentAnalysisService.read_document()` with a real `TesseractOCRAdapter`.
- Layout: `LayoutAnalysisService.analyze_layout()` with a real `OpenCVLayoutAnalyzer`.
- Color: `ColorAnalysisService.analyze_colors()` with a real `PillowColorAnalyzer`.
- Video: `VideoAnalysisService.analyze_video()` with a real `OpenCVVideoProcessor` on a generated AVI.
- PDF: `PDFAnalysisService.analyze()` with real page rasterization, real Tesseract OCR and
  `orchestrator.reason_perception()`.

MCP and REST shared-service consistency was also verified for document, color, layout and video.

Result: **PASS**.

## 3. Release readiness: deferred limitations versus genuine blockers

### Deferred limitations (not release blockers for local-first operation)

- JobQueue reliability redesign.
- Database schema changes.
- Temp-file crash recovery after process crash.
- Typed fusion migration for all consumers.
- Expanded spatial/semantic/temporal conflict detection.
- REST PDF endpoint.
- Release deployment or publishing.

### Genuine release blockers / conditions

- Host memory pressure: PDF tests can fail when free RAM is below 1000 MB. This is an operational
  constraint and is reported by the resource gate; it is not a code defect.
- No live Ollama model-quality run was performed in C1.6; VLM quality remains unverified on this
  host.
- In-flight synchronous HTTP cancellation is not supported and is reported honestly as
  `cancellation_supported=False`.

Recommendation: release engineering may proceed as **PASS WITH LIMITATIONS**, with the three genuine
conditions documented in the release notes.
