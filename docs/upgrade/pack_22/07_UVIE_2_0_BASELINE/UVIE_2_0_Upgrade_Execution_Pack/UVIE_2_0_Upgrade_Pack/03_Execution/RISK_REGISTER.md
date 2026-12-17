# UVIE 2.0 Risk Register

| Risk | Impact | Mitigation | Trigger |
|---|---|---|---|
| Repository differs from assumptions | High | Phase 0 discovery; adapt specs to actual code | Missing modules/interfaces |
| Stronger VLM exceeds local RAM | High | Optional model adapter; benchmark before download | OOM/latency regression |
| OCR engine change reduces accuracy | High | Side-by-side labelled benchmark; retain fallback | CER/WER regression |
| PDF object count mistaken for figure count | High | Region classification and human review | False figure findings |
| Coordinate-system mismatch | High | Normalize units/origins and test transforms | Overlay misalignment |
| False confidence scores | High | Calibration or categorical confidence | Unvalidated numeric score |
| Schema breaks clients | High | Versioned adapters and contract tests | Consumer failures |
| Large/malformed PDF exhausts resources | High | Limits, timeouts, parser isolation | Resource spike |
| Visual regression false positives | Medium | Tolerance, perceptual metrics, human confirmation | Noise-heavy diff |
| Licence incompatibility | Medium | Dependency/licence review | New dependency |
| Missing original Book 1 PDF | Medium | Mark historical reproduction unavailable; synthetic fixtures labelled | Fixture absent |
| Scope expansion delays release | Medium | P0/P1/P2 priorities; phase gates | Unbounded feature requests |
