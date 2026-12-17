# UVIE 2.0 — Data Contracts

Adapt to the repository's language and conventions. These are required semantic fields, not a demand to use a particular serialization format.

## Document
- document_id: stable identifier
- content_hash: cryptographic hash of input bytes
- source_name: sanitized display name
- media_type
- page_count (when applicable)
- ingestion_timestamp
- parser_versions
- processing_profile
- job_id

## Page
- page_id and page_index (clearly define zero- vs one-based indexing)
- width, height, units, rotation
- media/crop/trim/bleed boxes when available
- rendered_image_reference (optional)
- native_text_presence
- object and region references

## Region
- region_id, page_id
- bounding_box with coordinate system and units
- region_type and detection_method
- source object references
- geometry confidence/quality metadata

## Evidence
- evidence_id
- claim_type
- source_type: PDF_NATIVE, PDF_OBJECT, RENDERED_PIXEL, CV, OCR, VLM, HUMAN, EXTERNAL_REFERENCE
- method and analyzer version
- page_id and region/bounding box where relevant
- measured_value or bounded text excerpt
- confidence/quality score and score semantics
- timestamp, job_id, input hash
- raw artefact reference where safe

## Finding
- finding_id, rule_id, claim_type
- title, description
- status: VERIFIED, PROBABLE, UNVERIFIED, CONFLICTED, REJECTED
- severity: CRITICAL, HIGH, MEDIUM, LOW, INFO
- confidence: numeric or categorical with documented calibration
- evidence_ids
- page/region location
- rationale and verification policy version
- reviewer decision/rationale when applicable

## Review
- reviewer_action: ACCEPT, REJECT, RESOLVE, DEFER
- reviewer_id or local actor identifier (privacy-aware)
- rationale
- timestamp
- linked finding and evidence IDs

## Report
- report_id, document hash, profile, software versions
- summary counts by status and severity
- findings and evidence index
- analyzer failures/skips
- review state
- generation timestamp

## Contract rules
- Explicit schema version.
- Unknown fields tolerated where safe; required fields validated.
- No confidence score without defined meaning.
- Null/unknown is not false/absent.
- Every finding references at least one evidence item, except a clearly marked system/process finding.
- Preserve backward-compatible output adapters where possible.
