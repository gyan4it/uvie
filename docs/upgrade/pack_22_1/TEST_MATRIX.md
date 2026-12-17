# Test Matrix

| Area | Test | Required evidence |
|---|---|---|
| Image ingest | Decode, orientation, dimensions | Expected geometry |
| Preparation | Resize/crop/tiling | Deterministic fixtures |
| Ollama request | Payload schema and image attachment | Sanitized metadata |
| Response | Envelope and stream aggregation | Raw/extracted comparison |
| VIRL | Outcome classification | Status mapping tests |
| Claim parser | JSON/fenced/plain/partial/empty/malformed | Fixture coverage |
| Validation | Required fields/limits/duplicates | Accepted/rejected fixtures |
| Fusion mapping | Contract and provenance | Exact mapped claim |
| Real fusion | Real response reaches fusion | Request trace |
| Conflict | VLM vs OCR | Conflict record |
| Fallback | VLM failure preserves deterministic result | Regression evidence |
| Resource | UVIE/Ollama/system memory | Sampled log |
| Interfaces | CLI/MCP/REST/SDK | Regression commands |
| Security | Redaction/path/size limits | Tests and review |
