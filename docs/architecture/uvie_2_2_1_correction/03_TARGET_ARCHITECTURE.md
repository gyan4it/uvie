# 03 — Target Architecture

**Document:** UVIE 2.2.1 Engineering Correction Specification  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## 1. Design Principles

1. **Single orchestration path.** One application-level visual reasoning orchestrator used by all transports (MCP, REST, CLI). Transport adapters only adapt requests/responses.
2. **Canonical domain model.** One geometry type, one evidence type, one status enum. Legacy types preserved as adapters.
3. **Evidence-first.** Every claim traces to measured evidence. VLM output is always `model_inferred`, never `verified`.
4. **Local-first.** No cloud dependencies. CPU-only. 8 GB RAM budget.
5. **Fail visible.** No silent exception swallowing. All errors surface with codes.
6. **Additive contracts.** New fields and types are additive. Existing APIs preserved.

---

## 2. Target Architecture Diagram

```mermaid
graph TB
    subgraph Transport["Transport Layer"]
        MCP["MCP Server (stdio)<br/>11 tools"]
        REST["REST API (FastAPI)<br/>11 routes"]
        CLI["CLI (argparse)<br/>12 commands"]
    end

    subgraph Application["Application Layer"]
        VRO["VisualReasoningOrchestrator<br/>(canonical, single path)"]
        IAS["ImageAnalysisService"]
        CAS["ColorAnalysisService"]
        DAS["DocumentAnalysisService"]
        LAS["LayoutAnalysisService"]
        VAS["VideoAnalysisService"]
        EF["EvidenceFusion"]
        VRL["VIRL (claim validation)"]
        PR["PerceptionResult builder"]
        PG["PerceptionGraph builder"]
    end

    subgraph Domain["Domain Layer"]
        MM["Canonical Models<br/>(BoundingBox, Finding, Evidence, AnalysisResult)"]
        PM["Perception Models<br/>(BBox alias, Claim alias, Provenance)"]
        EE["EvidenceEnvelope"]
        EN["Enums (Status incl. PARTIAL/SKIPPED)"]
        PO["Ports (Protocols)"]
    end

    subgraph Infra["Infrastructure / Adapters"]
        OA["OllamaAdapter (VLM)"]
        TA["TesseractOCRAdapter (OCR)"]
        OLA["OpenCVLayoutAnalyzer"]
        PCA["PillowColorAnalyzer"]
        OVP["OpenCVVideoProcessor"]
        PI["PdfIngestor (PyMuPDF)"]
        PV["PathValidator"]
        CM["CacheManager"]
        JQ["JobQueue"]
        RG["ResourceGate"]
    end

    MCP --> VRO
    REST --> VRO
    CLI --> VRO

    VRO --> IAS
    VRO --> CAS
    VRO --> DAS
    VRO --> LAS
    VRO --> VAS
    VRO --> EF
    VRO --> VRL
    VRO --> PR
    VRO --> PG

    IAS --> OA
    DAS --> TA
    LAS --> OLA
    CAS --> PCA
    VAS --> OVP

    VRO --> PI
    VRO --> PV
    VRO --> CM
    VRO --> JQ
    VRO --> RG

    VRO --> MM
    VRO --> PM
    VRO --> EE
    VRO --> EN
    VRO --> PO
```

---

## 2. Component Responsibilities

### 2.1 Transport layer (thin adapters)

| Transport | Responsibility | Must NOT do |
|---|---|---|
| MCP Server | Tool discovery, request/response serialization, path resolution | Orchestration, CV analysis, OCR, VLM inference |
| REST API | HTTP routing, request validation, response serialization | Orchestration, CV analysis, OCR, VLM inference |
| CLI | Argument parsing, output formatting | Orchestration, CV analysis, OCR, VLM inference |

All three transports call the same `VisualReasoningOrchestrator.reason()` method.

### 2.2 Application layer (canonical orchestration)

| Component | Responsibility |
|---|---|
| `VisualReasoningOrchestrator` | Single entry point. Infers capabilities, runs selected services, aggregates evidence, builds perception result. |
| `ImageAnalysisService` | VLM inference only. No layout/OCR/color logic. |
| `ColorAnalysisService` | Deterministic color palette extraction. |
| `DocumentAnalysisService` | OCR text extraction and region detection. |
| `LayoutAnalysisService` | Deterministic layout analysis (regions, edges, alignment). |
| `VideoAnalysisService` | Video probe + bounded frame sampling. |
| `EvidenceFusion` | Combine CV/OCR/VLM outputs with conflict detection. |
| `VIRL` | Claim extraction, validation, terminal outcome classification. |
| `PerceptionResult builder` | Convert aggregated results to typed `PerceptionResult`. |
| `PerceptionGraph builder` | Build relationship graph from perception result. |

### 2.3 Domain layer

| Component | Responsibility |
|---|---|
| `BoundingBox` (= `BBox` alias) | Single geometry type. |
| `Finding` (= `Claim` alias) | Single semantic assertion type (with `status` field). |
| `Evidence` | Single evidence record (merged with Provenance). |
| `AnalysisResult` | Legacy result (preserved for backward compat). |
| `PerceptionResult` | v2.0 perception contract (typed, not dict). |
| `EvidenceEnvelope` | Unified evidence contract (Phase 3). |
| `Status` enum | Complete lifecycle: PENDING, RUNNING, COMPLETED, PARTIAL, SKIPPED, FAILED, CANCELLED, ERROR. |
| `EvidenceStatus` | MEASURED, OCR_DETECTED, MODEL_INFERRED, CROSS_VALIDATED, UNVERIFIED, CONTRADICTED. |

### 2.4 Infrastructure

| Component | Responsibility |
|---|---|
| `OllamaAdapter` | VLM inference via Ollama HTTP API. |
| `TesseractOCRAdapter` | OCR text extraction. |
| `OpenCVLayoutAnalyzer` | Layout analysis. |
| `PillowColorAnalyzer` | Color palette. |
| `OpenCVVideoProcessor` | Video probe + frame extraction. |
| `PdfIngestor` | PDF text extraction + page classification. |
| `PathValidator` | Allowed-root enforcement. |
| `CacheManager` | VLM result caching (fingerprint-based). |
| `JobQueue` | Resumable job tracking. |
| `ResourceGate` | RAM precheck before heavy operations. |

---

## 3. Data Flow (canonical)

```
User request (image/PDF/video + question)
  │
  ▼
Transport adapter (MCP/REST/CLI)
  │  - validate path (PathValidator)
  │  - resolve asset (MediaAsset)
  │
  ▼
VisualReasoningOrchestrator.reason(question, asset, capabilities)
  │
  ├── 1. Infer capabilities (keyword + explicit)
  │
  ├── 2. Run selected deterministic services (parallel where safe):
  │     ├── ColorAnalysisService.analyze_colors()
  │     ├── DocumentAnalysisService.read_document() (OCR)
  │     ├── LayoutAnalysisService.analyze_layout()
  │     └── VideoAnalysisService.analyze_video() (if video)
  │
  ├── 3. Run VLM inference (if image.analyze in capabilities):
  │     └── ImageAnalysisService.analyze() → OllamaAdapter
  │
  ├── 4. Evidence fusion:
  │     └── EvidenceFusion.fuse(cv, ocr, vlm) → FusedEvidence
  │
  ├── 5. Claim validation (VIRL):
  │     └── VIRL.validate_claims(claims, evidence) → outcomes
  │
  ├── 6. Build PerceptionResult (typed):
  │     └── regions, text_blocks, measurements, claims, issues, engines
  │
  ├── 7. Build PerceptionGraph:
  │     └── nodes, edges (spatial relationships)
  │
  └── 8. Return structured result
  │
  ▼
Transport adapter serializes response
```

---

## 4. Interface Boundaries

### 4.1 Transport → Application

Transport adapters call only:
- `VisualReasoningOrchestrator.reason(question, asset, capabilities)` for compound analysis.
- Individual services for single-capability endpoints (colors, OCR, layout, video).
- `PathValidator.resolve_allowed_path()` for security.

Transport adapters must NOT:
- Import `OpenCVLayoutAnalyzer`, `TesseractOCRAdapter`, `OllamaAdapter` directly.
- Implement CV analysis, OCR, or VLM inference.
- Build perception results or graphs inline.

### 4.2 REST endpoint parity (CORRECTED)

**Review finding:** Full endpoint parity between MCP (11 tools) and REST (5 routes) is not required. REST endpoints should be selected based on actual use cases and security requirements.

**Shared orchestration (required):** Both MCP and REST must use the same `VisualReasoningOrchestrator` for compound analysis. This ensures identical results for the same input.

**Endpoint parity (recommended, not mandatory):**
- Keep existing 5 REST endpoints (health, analyze/image, analyze/colors, analyze/document, analyze/layout, analyze/video).
- Add `POST /v1/perceive` (compound perception) — needed for REST clients.
- Add `POST /v1/analyze/visual_question` — needed for REST clients.
- Do NOT add REST endpoints for compare, audit, tile, analyze_pdf unless there is a demonstrated use case. These are MCP-specific tools with complex input/output.
- REST endpoints must wrap all exceptions using `_map_exception` (currently only catches MediaValidationError and PathSecurityError).

### 4.2 Application → Domain

Application services use domain types (`MediaAsset`, `AnalysisRequest`, `AnalysisResult`, `Finding`, `Evidence`, `Status`) and ports (protocols). They must NOT import vendor SDKs.

### 4.3 Application → Infrastructure

Application services call adapter methods through port protocols. Infrastructure adapters implement the protocols. The orchestrator wires concrete adapters at startup.

---

## 5. Mermaid Architecture Diagram

```mermaid
graph LR
    subgraph Clients
        A[AI Client / MCP Host]
        B[HTTP Client]
        C[CLI User]
    end

    subgraph Transport
        D[MCP Server]
        E[REST API]
        F[CLI]
    end

    subgraph Orchestrator
        G[VisualReasoningOrchestrator]
    end

    subgraph Services
        H[ImageAnalysis]
        I[ColorAnalysis]
        J[DocumentAnalysis]
        K[LayoutAnalysis]
        L[VideoAnalysis]
    end

    subgraph Evidence
        M[EvidenceFusion]
        N[VIRL]
        O[PerceptionResult]
        P[PerceptionGraph]
    end

    subgraph Adapters
        Q[OllamaAdapter]
        R[TesseractOCR]
        S[OpenCV Layout]
        T[Pillow Colors]
        U[OpenCV Video]
        V[PdfIngestor]
    end

    A --> D
    B --> E
    C --> F

    D --> G
    E --> G
    F --> G

    G --> H
    G --> I
    G --> J
    G --> K
    G --> L

    G --> M
    G --> N
    G --> O
    G --> P

    H --> Q
    J --> R
    K --> S
    I --> T
    L --> U
    G --> V
```

---

## 6. Migration from Current to Target

| Current | Target | Action |
|---|---|---|
| `_run_unified_pipeline` in tools.py | `VisualReasoningOrchestrator.reason()` | Extract to application service |
| `ImageAnalysisService.analyze` (VLM only) | Keep as-is, called by orchestrator | No change |
| `LayoutAnalysisService` (not wired) | Wire into orchestrator | Add to `build_default_server()` |
| `VisualReasoningOrchestrator` (unused) | Instantiate and wire | Add to `build_default_server()` |
| `DefaultTaskRouter` (test only) | Consolidate with `PolicyTaskRouter` | Deprecate `DefaultTaskRouter` |
| `_FakeTaskRouter` (REST stub) | Replace with `PolicyTaskRouter` | Update `create_default_app()` |
| MCP 11 tools / REST 5 routes | Align REST to MCP capabilities | Add missing REST endpoints |
| `BoundingBox` / `BBox` duplicate | Alias `BBox = BoundingBox` | Add alias in perception.py |
| `Finding` / `Claim` duplicate | Add `status` to `Finding`, alias `Claim = Finding` | Modify models.py |
| `Status` (2 values) | Add PENDING, RUNNING, PARTIAL, SKIPPED, FAILED, CANCELLED | Modify enums.py |

---

*Document 03 of 10. See `04_CANONICAL_DOMAIN_CONTRACTS.md` for proposed domain entities.*
