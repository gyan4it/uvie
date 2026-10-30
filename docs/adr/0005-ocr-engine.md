# ADR-0005: OCR engine

## Status

Proposed

## Decision

OCR is provided through a replaceable `OCRAdapter` port behind the intelligence layer. No specific OCR engine is selected or imported by application/domain code. OCR/document extraction is P1 (FR-005), deferred until P07.

## Rationale

ADR-005 (model adapters are replaceable) and component spec §4 (OCRAdapter) require isolation of OCR engine choice. Selecting an engine now would couple domain code to a vendor SDK and risk licence/availability issues before a benchmarked local test set is available.

## Consequences

- OCRAdapter returns provider-neutral domain objects (text spans, region boxes, reading order, language/engine metadata).
- Application code never imports a specific OCR SDK.
- OCR benchmark baseline uses a small, licensed, representative local test set.

## Open choice

Which OCR engine (e.g. Tesseract, EasyOCR, PaddleOCR) to adopt after licence review and local benchmarking.
