# UVIE 2.0 Target Architecture

## Architectural intent

UVIE is a universal perception foundation with specialized document-QA intelligence built on top. Core perception should not be coupled to a particular VLM, OCR engine, PDF library, user interface, or document publishing profile.

## Logical components

1. Ingestion and job orchestration
2. Structural document extraction
3. Visual computer-vision analysis
4. OCR adapters
5. Semantic VLM adapters
6. Evidence/provenance store
7. Claim-specific verification and conflict resolver
8. Document QA rule packs
9. Human review workflow
10. Reporting/export
11. Resource and operational telemetry

Map these boundaries onto the actual repository. They are logical responsibilities, not mandatory directory names.

## Data flow

Input -> validation/hash -> page rendering/extraction -> parallel analyzers -> normalized evidence -> candidate findings -> claim-specific verification -> review queue/report.

Analyzers should emit evidence, not final authoritative decisions. Verification policy turns evidence into finding status.

## Evidence source authority is claim-specific

Examples:
- Page size/rotation: PDF page metadata and page boxes.
- Extractable text: native PDF text extraction.
- Visible appearance: rendered page pixels.
- Hyperlink existence/destination: PDF annotations/actions and link validation.
- OCR text: OCR output with confidence and coordinates; not equal to native text.
- Semantic page type: VLM/classifier suggestion corroborated by structural and visual signals.
- Aesthetic quality: subjective reviewer judgment unless an objective measurable criterion is defined.

No universal source ranking is valid for every claim.

## Resilience

- Each analyzer is optional and independently failure-tolerant.
- A missing VLM must not prevent structural analysis.
- A failed OCR engine must not invalidate native text extraction.
- Every job has bounded resources, cancellation and resumability.
- Cache keys include document hash, page, analyzer version, config and model identity.
- Model outputs are schema-validated and treated as untrusted input.

## Core and specialization

**UVIE Core Perception:** general image/document regions, text/object/spatial observations, evidence normalization.

**UVIE Document QA:** document-specific rules for books, worksheets, reports, exam papers, publishing PDFs and other configured profiles.

Do not hard-code KDP assumptions into the universal core.
