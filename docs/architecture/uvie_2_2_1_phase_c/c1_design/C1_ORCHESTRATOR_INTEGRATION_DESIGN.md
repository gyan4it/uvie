# C1 — Orchestrator Integration Design

**Document:** UVIE 2.2.1 Phase C1 — Orchestrator Wiring Design Review  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`  
**Phase B status:** PASS WITH LIMITATIONS (closure audit complete)

---

## 1. Existing architecture

### 1.1 Current orchestration paths

| Path | Entry | Orchestrator | Capabilities |
|---|---|---|---|
| MCP `uvie_analyze_image` | `tools.py:_run_unified_pipeline()` | None (inline) | Layout, colors, OCR, tiling, VLM, fusion, graph |
| MCP `uvie_perceive` | `tools.py:_run_unified_pipeline()` | None (inline) | Same as above |
| MCP `uvie_analyze_layout` | `ImageAnalysisService.analyze()` | None | Layout only (VLM fallback) |
| REST `POST /v1/analyze/image` | `image_service.analyze()` | None | VLM only (with cache) |
| REST `POST /v1/analyze/layout` | `layout_service.analyze_layout()` | None | Layout only |
| CLI `perceive` | `build_default_server()._registry.call_tool()` | None (MCP path) | Full pipeline |

### 1.2 Existing orchestrator

`DefaultVisualReasoningOrchestrator` (visual_reasoning_service.py:86):
- Constructor: image_service, color_service, document_service, layout_service, video_service.
- `reason(question, asset, capabilities)` → dict with measured_facts, extracted_text, model_interpretation, evidence, limitations, fusion, validation_results.
- Now uses EvidenceValidator and EvidenceFusion (B6).
- **Not instantiated in production.**

### 1.3 Duplication

- MCP `_run_unified_pipeline` (320 lines) duplicates orchestrator logic.
- REST uses a different (simpler) path.
- CLI `perceive` reuses MCP path.
- No single canonical pathway.

---

## 2. Proposed C1 architecture

### 2.1 Canonical orchestration entry point

```
VisualReasoningOrchestrator (application layer)
    ↑
    ├── MCP ToolRegistry (transport)
    ├── REST routes (transport)
    └── CLI perceive command (transport)
```

**One entry point:** `VisualReasoningOrchestrator.reason(question, asset, capabilities)`.

All transports call this method. Transport adapters only:
- Resolve paths (security).
- Construct MediaAsset.
- Call orchestrator.
- Serialize response.

### 2.2 Dependency ownership and lifecycle

```python
# build_default_server() (revised)
orchestrator = DefaultVisualReasoningOrchestrator(
    image_service=image_service,
    color_service=color_service,
    document_service=document_service,
    layout_service=LayoutAnalysisService(OpenCVLayoutAnalyzer()),  # NEW
    video_service=video_service,
)
```

- Services are created once at startup.
- Orchestrator is created once and shared.
- Services are injected into orchestrator (not created per-request).
- `close()` called on shutdown (releases OllamaAdapter connection).

### 2.3 How duplicate paths are prevented

1. `_run_unified_pipeline` body moves to `orchestrator.reason()`.
2. MCP `uvie_analyze_image` calls `orchestrator.reason()` instead.
3. MCP `uvie_perceive` calls `orchestrator.reason()` with vlm_policy="auto".
4. REST `analyze_image` calls `orchestrator.reason()` instead of `image_service.analyze()`.
5. `_run_unified_pipeline` method is removed from tools.py.
6. No transport adapter contains business logic.

### 2.4 Component responsibilities

| Component | Responsibility | Must NOT do |
|---|---|---|
| VisualReasoningOrchestrator | Canonical orchestration: capabilities, services, fusion, validation, graph | Transport serialization |
| ImageAnalysisService | VLM inference only | Layout, OCR, colors |
| ColorAnalysisService | Color palette | VLM, OCR |
| DocumentAnalysisService | OCR extraction | VLM, layout |
| LayoutAnalysisService | Layout analysis | VLM, OCR |
| VideoAnalysisService | Video probe + frames | VLM |
| EvidenceFusion | Fuse evidence with conflicts | Orchestration |
| EvidenceValidator | Validate evidence | Orchestration |
| MCP ToolRegistry | Tool dispatch, path resolution, serialization | Business logic |
| REST routes | HTTP routing, validation, serialization | Business logic |

---

## 3. Evidence lifecycle (C1 execution sequence)

```
1. Request intake (transport)
   └── Validate path, construct MediaAsset

2. Evidence acquisition (orchestrator)
   └── Run selected services (color, OCR, layout, video, VLM)

3. Evidence identity assignment (orchestrator)
   └── Assign IDs (existing UUIDs, str_id for serialization)

4. Provenance capture (services)
   └── Each service attaches Provenance to its output

5. Conversion and diagnostics (orchestrator)
   └── Convert findings to claims (finding_to_claim)
   └── Run conversion diagnostics (optional)

6. Relationship construction (orchestrator)
   └── Build PerceptionGraph (build_perception_graph)
   └── Add typed relationships (EvidenceRelation)

7. Evidence validation (orchestrator)
   └── EvidenceValidator.validate() on each evidence item
   └── Exclude ERROR-level from fusion

8. Fusion eligibility (orchestrator)
   └── Filter eligible evidence (is_eligible=True)

9. Evidence fusion (orchestrator)
   └── EvidenceFusion.fuse() with typed inputs
   └── Conflict detection (numeric, spatial)
   └── Cross-validation (OCR match)

10. Orchestrated reasoning (orchestrator)
    └── Compose answer from measured_facts, extracted_text, model_interpretation

11. Response serialization (transport)
    └── Serialize PerceptionResult or AnalysisResult
    └── Attach fusion, graph, validation results
```

### Implemented vs proposed

| Stage | Status |
|---|---|
| 1-2 (acquisition) | Implemented in services |
| 3 (identity) | Implemented (Phase A/B1) |
| 4 (provenance) | Implemented (Phase B2) but not populated in production |
| 5 (conversion) | Implemented (Phase A) |
| 6 (relationships) | Implemented (Phase B4) but not used in graph construction |
| 7 (validation) | Implemented (Phase B5) but not wired into services |
| 8-9 (fusion) | Implemented (Phase B6) in orchestrator but orchestrator not wired |
| 10 (reasoning) | Implemented in orchestrator but not wired |
| 11 (serialization) | Implemented in transport |

**C1 task:** Wire stages 7-11 into production via orchestrator.

---

## 4. MCP integration

### 4.1 Required changes to UvieMCPServer

```python
class UvieMCPServer:
    def __init__(self, ..., orchestrator: VisualReasoningOrchestrator | None = None):
        self._orchestrator = orchestrator
        self._registry = ToolRegistry(
            ...,
            orchestrator=orchestrator,
        )
```

### 4.2 ToolRegistry changes

```python
class ToolRegistry:
    def __init__(self, ..., orchestrator: Any | None = None):
        self._orchestrator = orchestrator
```

- `uvie_analyze_image`: if orchestrator available, call `orchestrator.reason()`. Otherwise fall back to current path (backward compat).
- `uvie_perceive`: same.
- All other tools: unchanged.

### 4.3 Backward compatibility

- If orchestrator is None (e.g., tests), fall back to current behavior.
- Output shape preserved: same keys, same structure.

---

## 5. REST integration

### 5.1 create_default_app changes

```python
def create_default_app(config=None):
    ...
    orchestrator = DefaultVisualReasoningOrchestrator(
        image_service=image_service,
        color_service=color_service,
        document_service=document_service,
        layout_service=LayoutAnalysisService(OpenCVLayoutAnalyzer()),
        video_service=video_service,
    )
    ...
    router = create_router(..., orchestrator=orchestrator)
```

### 5.2 create_router changes

```python
def create_router(..., orchestrator=None):
    ...
    @router.post("/v1/perceive")
    def perceive(request: PerceiveRequest):
        if orchestrator is None:
            raise HTTPException(503)
        asset = _resolve_asset(request.source, allowed_roots)
        result = orchestrator.reason(request.question, asset)
        return {"status": "completed", "result": result}
```

### 5.3 Error handling

- Catch `ModelNotConfiguredError` → 400 (MODEL_NOT_CONFIGURED).
- Catch `AdapterUnavailableError` → 503 (ADAPTER_UNAVAILABLE).
- Catch `MediaValidationError`, `PathSecurityError` → 403/422.
- All other exceptions → 500 (INTERNAL_ERROR).

---

## 6. Failure and recovery

| Failure | Behavior |
|---|---|
| Invalid evidence | ERROR-level excluded from fusion. Surfaced in limitations. |
| Partial evidence acquisition | Available evidence included. Missing captured as limitation. |
| Model/adapter failure | ADAPTER_UNAVAILABLE or MODEL_TIMEOUT error. Deterministic results still returned. |
| Fusion failure | Fusion returns None. Limitation recorded. |
| MCP disconnection | Server stops. No partial state (stateless). |
| REST timeout | HTTP 504. Client retries. |
| Cancellation | Cooperative (checked between pages). Not propagated to VLM/OCR. |
| Memory exhaustion | ResourceGate refuses heavy operation. Returns error. |

### No retry for non-idempotent operations

- VLM inference is not retried (expensive, non-idempotent).
- OCR is not retried (deterministic, but expensive).
- PDF rasterization is not retried (I/O intensive).
- Only cache lookups are retried (idempotent).

---

## 7. Source files expected to change

| File | Change |
|---|---|
| `src/uvie/adapters/mcp/server.py` | Add orchestrator to build_default_server(). |
| `src/uvie/adapters/mcp/tools.py` | Add orchestrator param to ToolRegistry. Update analyze_image and perceive handlers. |
| `src/uvie/api/app.py` | Add orchestrator to create_default_app(). Replace _FakeTaskRouter. |
| `src/uvie/api/routes.py` | Add orchestrator param to create_router(). Add perceive/visual_question endpoints. Fix error handling. |
| `src/uvie/api/schemas.py` | Add PerceiveRequest, VisualQuestionRequest schemas. |
| `src/uvie/application/visual_reasoning_service.py` | Already enhanced (B6). May need minor adjustments. |

---

## 8. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Output shape change | Medium | Preserve exact output. Add parity tests. |
| REST error handling change | Low | Additive. New error codes, not removed. |
| Orchestrator wiring may break tests | Medium | Fallback to current path if orchestrator is None. |
| Phase C may introduce regressions | Medium | Run full test suite after each stage. |

---

*Document: C1_ORCHESTRATOR_INTEGRATION_DESIGN.md*  
*See C1_API_CONTRACTS.md for API contracts.*