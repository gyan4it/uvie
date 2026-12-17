# EvidenceFusion End-to-End Test Plan

| ID | Scenario | Required behavior |
|---|---|---|
| EF-01 | Real valid VLM claim | Reaches fusion with request/model/source provenance |
| EF-02 | Empty response | Explicit failure, not successful no-findings |
| EF-03 | Malformed JSON | Schema failure or rejected claim with reason |
| EF-04 | VLM/OCR agreement | Both observations retained and linked |
| EF-05 | VLM/OCR conflict | Conflict flagged; no silent VLM override |
| EF-06 | VLM-only claim | Remains MODEL_INFERRED / UNVERIFIED |
| EF-07 | Timeout | Deterministic pipeline remains usable |
| EF-08 | Duplicate claim | Deduplicated safely without losing traceability |
| EF-09 | Unsupported field | Rejected with reason |
| EF-10 | No real claims | Real integration marked NOT DEMONSTRATED |

Mocks prove interface plumbing only. Positive real-model integration requires at least one benchmark-derived response traced through the production conversion and fusion path. If none exists, report the exact reason and release impact.
