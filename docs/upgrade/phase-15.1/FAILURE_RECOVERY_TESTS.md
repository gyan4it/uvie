# Failure and Recovery Tests (Phase 15.1)

## Controlled failures tested

| Test | Result | Evidence |
|---|---|---|
| Invalid path (traversal) | PathSecurityError, code PATH_NOT_ALLOWED | failure_results.json |
| Missing PDF file | FileNotFoundError | failure_results.json |
| Invalid model output (string) | ModelOutputValidationError | failure_results.json |
| Invalid model output (wrong type) | ModelOutputValidationError | failure_tests.py |
| Cache corruption (bad JSON) | Gracefully returns None (no crash) | failure_results.json |
| Interrupted job (page failure) | Job status "failed", failed_pages recorded, errors logged | failure_results.json |
| Empty OCR result | Covered by tesseract adapter tests (uncertain list) | test_tesseract_adapter.py |

## Observations
- All security errors return stable codes and safe messages.
- Missing files raise clear FileNotFoundError.
- Invalid model output raises typed ModelOutputValidationError.
- Cache corruption is handled gracefully (returns None).
- Job failures are recorded per page without crashing the queue.
- No silent failures observed.