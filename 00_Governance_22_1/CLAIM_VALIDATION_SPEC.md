# Claim Validation and Provenance

Every claim must retain claim ID, statement, category, source type, request ID, model ID/digest for VLM, asset/page reference and verification status. Include confidence, coordinates or severity only when supported by the actual contract/source.

VLM-only claims remain `MODEL_INFERRED` / `UNVERIFIED`. Corroboration must retain independent source links. Conflicts preserve both observations and are flagged. Human review records the review action. Rejected claims retain rejection reasons.

Test JSON, fenced JSON, free text, partial/truncated JSON, empty/None/whitespace, malformed objects, missing fields, oversized output and duplicates. Enforce schema and size limits. Do not silently turn arbitrary prose into verified findings.

Verify existing VIRL statuses before relying on names. Reported taxonomy: `SUCCESS_WITH_CLAIMS`, `SUCCESS_NO_CLAIMS`, `PARTIAL`, `FAILED_EMPTY_RESPONSE`, `FAILED_TIMEOUT`, `FAILED_TRANSPORT`, `FAILED_MODEL`, `FAILED_SCHEMA`, `SKIPPED_BY_POLICY`, `CANCELLED`. Preserve compatibility if repository names differ.

Syntactic validity, fluent wording, repetition and model-reported confidence do not establish truth.
