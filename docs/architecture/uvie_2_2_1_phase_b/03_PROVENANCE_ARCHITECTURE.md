# 03 — Provenance Architecture

**Document:** UVIE 2.2.1 Phase B — Evidence and Provenance Architecture  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## 1. Current Provenance Implementation

### 1.1 Domain Provenance (perception.py)

```python
@dataclass(frozen=True)
class Provenance:
    engine: str
    method: str
    model_id: str | None = None
    coordinate_space: CoordinateSpace = CoordinateSpace.PIXEL
    source_hash: str | None = None
    timestamp: datetime = field(default_factory=_utc_now)
    preprocessing: list[str] = field(default_factory=list)
```

### 1.2 EvidenceEnvelope provenance (evidence_envelope.py)

`provenance: dict[str, Any]` — untyped dictionary. Populated with model_id, prompt_version, outcome, task, etc. in factory methods.

### 1.3 ModelMetadata (models.py)

```python
@dataclass(frozen=True)
class ModelMetadata:
    adapter: str = ""
    model_id: str = ""
    runtime: str | None = None
    prompt_version: str | None = None
    timing_ms: dict[str, int] | None = None
```

### 1.4 Gaps

- `Provenance.from_evidence()` has limited data (Evidence lacks engine/model_id/source_hash).
- `EvidenceEnvelope.provenance` is `dict[str, Any]` (untyped).
- No transformation history tracking.
- No parent evidence references in provenance.
- `ModelMetadata` and `Provenance` overlap (both track model_id, runtime).

---

## 2. Proposed Provenance Architecture

### 2.1 Typed provenance for EvidenceEnvelope

Replace `provenance: dict[str, Any]` with a typed `ProvenanceRecord`:

```python
@dataclass(frozen=True)
class ProvenanceRecord:
    engine: str = "unknown"
    method: str = "unknown"
    model_id: str | None = None
    model_digest: str | None = None
    adapter: str | None = None
    prompt_version: str | None = None
    coordinate_space: CoordinateSpace = CoordinateSpace.PIXEL
    source_hash: str | None = None
    timestamp: datetime = field(default_factory=_utc_now)
    duration_ms: float | None = None
    preprocessing: list[str] = field(default_factory=list)
    parent_evidence_ids: list[str] = field(default_factory=list)
    transformation_history: list[str] = field(default_factory=list)
```

**Backward compat:** Keep `provenance: dict[str, Any]` in EvidenceEnvelope but add a typed `provenance_record: ProvenanceRecord | None` field (additive). Factory methods populate both.

### 2.2 Provenance for domain models

Extend `Provenance` (perception.py) with:
- `model_digest: str | None` (from OllamaAdapter.cache_identity)
- `adapter: str | None`
- `duration_ms: float | None`
- `parent_evidence_ids: list[str]`
- `transformation_history: list[str]`

### 2.3 Provenance capture points

| Subsystem | Engine | Method | Model ID | Source hash | Coordinate space |
|---|---|---|---|---|---|
| CV (OpenCV) | "opencv" | "contour_detection" | None | asset SHA-256 | PIXEL |
| OCR (Tesseract) | "tesseract" | "adaptive_preprocessing" | None | asset SHA-256 | PIXEL |
| VLM (Ollama) | "ollama" | "generate" | model_id | asset SHA-256 | PIXEL |
| PDF (PyMuPDF) | "pymupdf" | "text_extraction" | None | file SHA-256 | PDF_POINTS |
| Color (Pillow) | "pillow" | "palette_extraction" | None | asset SHA-256 | PIXEL |
| Video (OpenCV) | "opencv" | "frame_sampling" | None | asset SHA-256 | PIXEL |

### 2.4 Unknown provenance

When provenance information is unavailable:
- `engine = "unknown"`
- `method = "unknown"`
- `model_id = None`
- `source_hash = None`
- `coordinate_space = CoordinateSpace.PIXEL` (default)
- `timestamp = datetime.now(UTC)` (current time, not fabricated)

**Rule:** Never fabricate provenance. Unknown fields are explicitly None or "unknown".

### 2.5 Transformation history

Track transformations applied to evidence:

```python
transformation_history: list[str] = field(default_factory=list)
# Examples: ["resized_to_1024", "ocr_preprocessing_adaptive", "tiled_4x4"]
```

This is populated by adapters and services as they process evidence.

---

## 3. Do Not Fabricate

- `Provenance.from_evidence()` remains a conversion helper (Phase A correction). It does not claim composition.
- `Evidence` does not contain a `Provenance` object. They are separate concepts.
- `EvidenceEnvelope.provenance` is a dict for backward compat. Typed `ProvenanceRecord` is additive.
- Unknown provenance fields are explicitly "unknown"/None, never guessed.

---

## 4. Affected Files

| File | Change |
|---|---|
| `src/uvie/domain/perception.py` | Extend `Provenance` with model_digest, adapter, duration_ms, parent_evidence_ids, transformation_history. |
| `src/uvie/domain/evidence_envelope.py` | Add `ProvenanceRecord` dataclass. Add `provenance_record: ProvenanceRecord \| None` to EvidenceEnvelope (additive). |
| `src/uvie/application/perception_adapter.py` | Update `Provenance.from_evidence()` to use new fields. |
| `src/uvie/adapters/models/ollama_adapter.py` | Populate model_digest in provenance. |
| `src/uvie/adapters/mcp/tools.py` | Populate provenance in perception pipeline. |

---

## 5. Acceptance Criteria

1. `Provenance` has 12 fields (7 existing + 5 new).
2. `Provenance.from_evidence()` works with existing Evidence (limited data).
3. `EvidenceEnvelope` has both `provenance: dict` and `provenance_record: ProvenanceRecord | None`.
4. All existing tests pass.
5. No fabricated provenance (unknown fields are "unknown"/None).

---

## 6. Risks and Trade-offs

| Risk | Mitigation |
|---|---|
| Extending Provenance breaks frozen dataclass construction | New fields have defaults. Existing construction works. |
| EvidenceEnvelope schema change breaks consumers | Additive: new field is Optional. Existing `provenance` dict preserved. |
| ProvenanceRecord duplicates Provenance | ProvenanceRecord is for EvidenceEnvelope (Pydantic). Provenance is for domain (dataclass). They serve different serialization needs. |

---

*Document 03 of 11. See `04_CONVERSION_DIAGNOSTICS_SPECIFICATION.md` for conversion diagnostics.*
