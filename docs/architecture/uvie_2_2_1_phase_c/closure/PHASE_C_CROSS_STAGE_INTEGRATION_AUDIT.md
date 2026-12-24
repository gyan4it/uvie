# Phase C Cross-Stage Integration Audit

## 1. Integration matrix

| Capability | Production wired | Unit tested | Integration tested | Notes |
|------------|------------------|-------------|--------------------|-------|
| VisualReasoningOrchestrator | Yes | Yes | Yes | Shared by MCP and REST |
| PolicyTaskRouter | Yes | Yes | Yes | Shared by MCP and REST |
| ReliableVisionAdapter / VIRL | Yes | Yes | Yes | Single adapter instance |
| ImageAnalysisService | Yes | Yes | Yes | Provenance populated |
| DocumentAnalysisService | Yes | Yes | Yes | Provenance populated |
| LayoutAnalysisService | Yes | Yes | Yes | Provenance populated |
| ColorAnalysisService | Yes | Yes | Yes | Provenance populated |
| VideoAnalysisService | Yes | Yes | Yes | Provenance and frame lineage |
| PDFAnalysisService | Yes (MCP) | Yes | Yes | Shared instance, no REST route |
| EvidenceValidator | Yes | Yes | Yes | Before fusion |
| EvidenceFusion | Yes | Yes | Yes | Conflict detection integrated |
| Provenance capture | Yes | Yes | Yes | All five services |
| Typed relationships | Yes (graph) | Yes | Yes | Additive graph member |
| Spatial conflict detection | Yes | Yes | Yes | Conservative and bounded |
| Semantic conflict detection | Yes | Yes | Yes | Rule-based |
| Temporal conflict detection | Yes | Yes | Yes | Rule-based |
| Typed fusion compatibility | Yes | Yes | Yes | Additive helpers |

## 2. Duplicate logic review

- MCP and REST use shared dependency construction.
- PDF processing has one application service; MCP is only a transport adapter.
- Conflict detection has one implementation in `conflict_detection.py`.
- No second PDF or conflict implementation remains in transport code.

## 3. Assumptions invalidated or preserved

- The v2.0 perception payload remains unchanged to preserve C1.1 parity.
- Legacy v1 schemas remain unchanged.
- REST remains a subset of MCP (no PDF route).
- JobQueue reliability remains separate work.
- In-flight HTTP cancellation remains unsupported and is reported honestly.
