# 04 — Canonical Domain Contracts

**Document:** UVIE 2.2.1 Engineering Correction Specification  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## 1. Geometry Contract

### 1.1 Problem

`BoundingBox` (models.py:17-26) and `BBox` (perception.py:23-32) are byte-identical dataclasses with 7 fields. No alias or conversion exists. `perception_adapter.py` does not map between them.

### 1.2 Canonical contract (BBox alias — VERIFIED SAFE)

**Compatibility proof:** `BoundingBox` (models.py:17-26) and `BBox` (perception.py:23-32) have identical field names, types, defaults, and order:
- `x_min: float`, `y_min: float`, `x_max: float`, `y_max: float`
- `space: CoordinateSpace = CoordinateSpace.PIXEL`
- `source_width: int | None = None`, `source_height: int | None = None`

Verified by constructor signature comparison (2026-12-20). All `BBox(...)` call sites use the same keyword arguments as `BoundingBox(...)`. The alias is safe.

```python
# models.py (canonical — unchanged)
@dataclass(frozen=True)
class BoundingBox:
    x_min: float
    y_min: float
    x_max: float
    y_max: float
    space: CoordinateSpace = CoordinateSpace.PIXEL
    source_width: int | None = None
    source_height: int | None = None

# perception.py (alias, backward compat)
from uvie.domain.models import BoundingBox
BBox = BoundingBox  # alias, not redefinition
```

**Consumer impact:** `perception.py` imports `BoundingBox` from `models.py` instead of redefining. All `BBox(...)` call sites continue to work via the alias. `BBox is BoundingBox` is True. Mypy sees them as identical (beneficial).

### 1.3 Coordinate space transformations

- `CoordinateSpace` enum: `PIXEL`, `NORMALISED`, `CROP_RELATIVE`.
- Canonical rule: all internal processing uses PIXEL space. NORMALISED and CROP_RELATIVE are output-only transforms.
- `BoundingBox.space` records the coordinate space of the stored values.
- No implicit conversion. Callers must explicitly convert using `source_width`/`source_height`.

---

## 2. Semantic Assertion Contract

### 2.1 Problem

`Finding` (models.py:54-63) and `Claim` (perception.py:84-93) represent the same concept (a semantic assertion) with different types:
- `Finding`: UUID id, category, label, description, source_type (SourceType enum), confidence, evidence_refs (list[UUID]), attributes (dict).
- `Claim`: str id, statement, source (str), status (EvidenceStatus), confidence, confidence_basis, evidence_refs (list[str]).

### 2.2 Canonical contract (CORRECTED — alias rejected)

**Review finding:** Direct alias `Claim = Finding` is **not safe**. Constructor signatures are incompatible:
- `Finding`: `finding_id: UUID`, `category`, `label`, `description`, `source_type: SourceType`, `confidence`, `evidence_refs: list[UUID]`, `attributes`
- `Claim`: `claim_id: str`, `statement`, `source: str`, `status: EvidenceStatus`, `confidence`, `confidence_basis`, `evidence_refs: list[str]`

A direct alias would break all existing `Claim(...)` call sites (using `statement`, `source`, `claim_id`, `status`, `confidence_basis`) and all `Finding(...)` call sites (using `finding_id`, `category`, `label`, `description`, `source_type`, `attributes`).

**Canonical contract (separate types with explicit conversion):**

Keep `Finding` and `Claim` as separate types. Add a conversion function in `perception_adapter.py`:

```python
# models.py (canonical Finding — unchanged, no new fields)
@dataclass(frozen=True)
class Finding:
    finding_id: UUID = field(default_factory=uuid4)
    category: str = ""
    label: str = ""
    description: str = ""
    source_type: SourceType = SourceType.VLM
    confidence: float | None = None
    evidence_refs: list[UUID] = field(default_factory=list)
    attributes: dict[str, Any] = field(default_factory=dict)

# perception.py (Claim — unchanged)
@dataclass(frozen=True)
class Claim:
    claim_id: str = field(default_factory=lambda: str(uuid4()))
    statement: str = ""
    source: str = "model"
    status: EvidenceStatus = EvidenceStatus.MODEL_INFERRED
    confidence: float | None = None
    confidence_basis: str | None = None
    evidence_refs: list[str] = field(default_factory=list)

# perception_adapter.py (explicit conversion)
def finding_to_claim(finding: Finding) -> Claim:
    return Claim(
        claim_id=str(finding.finding_id),
        statement=finding.description or finding.label,
        source=finding.source_type.value,
        status=EvidenceStatus.MODEL_INFERRED,  # default; caller may override
        confidence=finding.confidence,
        evidence_refs=[str(r) for r in finding.evidence_refs],
    )

def claim_to_finding(claim: Claim) -> Finding:
    return Finding(
        finding_id=UUID(claim.claim_id) if _is_uuid(claim.claim_id) else uuid4(),
        category="claim",
        label=claim.statement[:80],
        description=claim.statement,
        source_type=SourceType(claim.source) if claim.source in SourceType.__members__.values() else SourceType.VLM,
        confidence=claim.confidence,
        evidence_refs=[UUID(r) for r in claim.evidence_refs if _is_uuid(r)],
        attributes={"status": str(claim.status), "confidence_basis": claim.confidence_basis},
    )
```

**Backward compatibility:** Both types remain fully functional. No alias. Call sites are unchanged. Conversion is explicit and testable.

### 2.3 Evidence and Provenance Contract (CORRECTED — composition, not merge)

**Review finding:** Evidence and Provenance should remain separate types. Evidence is a data record; Provenance is lineage metadata. They should be composed, not merged.

**Canonical contract:**

```python
# models.py (Evidence — unchanged, no provenance fields added)
@dataclass(frozen=True)
class Evidence:
    evidence_id: UUID = field(default_factory=uuid4)
    kind: str = ""
    asset_ref: UUID = field(default_factory=uuid4)
    coordinates: dict[str, Any] | None = None
    timestamp_ms: int | None = None
    text_excerpt: str | None = None
    method: str | None = None
    limitations: list[str] = field(default_factory=list)

# perception.py (Provenance — unchanged)
@dataclass(frozen=True)
class Provenance:
    engine: str
    method: str
    model_id: str | None = None
    coordinate_space: CoordinateSpace = CoordinateSpace.PIXEL
    source_hash: str | None = None
    timestamp: datetime = field(default_factory=_utc_now)
    preprocessing: list[str] = field(default_factory=list)

# EvidenceEnvelope (Phase 3) — composes Evidence + Provenance
# EvidenceEnvelope already has provenance fields (engine, method, model_id, etc.)
# as part of its schema. No change needed.
```

**Relationship:** `Evidence` records what was measured. `Provenance` records how it was measured. `EvidenceEnvelope` (Phase 3) composes both. `Provenance.from_evidence()` factory creates provenance from an evidence record using `method` and `asset_ref` as inputs.

**Backward compatibility:** No changes to existing types. `EvidenceEnvelope` already carries provenance. No migration needed.

### 2.3.1 Problem

`Evidence` (models.py:65-75) and `Provenance` (perception.py:34-43) overlap in tracking method/engine but have different field sets.

### 2.3.2 Canonical contract

Merge provenance into `Evidence` as an optional field:

```python
# models.py (canonical — extend Evidence)
@dataclass(frozen=True)
class Evidence:
    evidence_id: UUID = field(default_factory=uuid4)
    kind: str = ""
    asset_ref: UUID = field(default_factory=uuid4)
    coordinates: dict[str, Any] | None = None
    timestamp_ms: int | None = None
    text_excerpt: str | None = None
    method: str | None = None
    limitations: list[str] = field(default_factory=list)
    # NEW: provenance fields (additive)
    engine: str | None = None
    model_id: str | None = None
    coordinate_space: CoordinateSpace = CoordinateSpace.PIXEL
    source_hash: str | None = None
    preprocessing: list[str] = field(default_factory=list)

# perception.py (Provenance becomes a view/factory)
@dataclass(frozen=True)
class Provenance:
    engine: str
    method: str
    model_id: str | None = None
    coordinate_space: CoordinateSpace = CoordinateSpace.PIXEL
    source_hash: str | None = None
    timestamp: datetime = field(default_factory=_utc_now)
    preprocessing: list[str] = field(default_factory=list)

    @classmethod
    def from_evidence(cls, ev: Evidence) -> "Provenance":
        return cls(
            engine=ev.engine or "unknown",
            method=ev.method or "unknown",
            model_id=ev.model_id,
            coordinate_space=ev.coordinate_space,
            source_hash=ev.source_hash,
            preprocessing=list(ev.preprocessing),
        )
```

---

## 3. Status Lifecycle Contract

### 3.1 Problem

`Status` enum (enums.py:30-33) has only `COMPLETED` and `ERROR`. The system produces `partial`, `skipped`, `failed` as free strings (perception.py:139, PDF handler).

### 3.2 Canonical contract

```python
class Status(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIAL = "partial"
    SKIPPED = "skipped"
    FAILED = "failed"
    CANCELLED = "cancelled"
    ERROR = "error"
```

`PerceptionResult.status` changes from `str` to `Status` (with `str` serialization via `.value`).

---

## 4. Evidence Status and Provenance Contract

### 4.1 Evidence status lifecycle

```
MEASURED → OCR_DETECTED → MODEL_INFERRED → CROSS_VALIDATED
                                    ↓
                              CONTRADICTED / UNVERIFIED
```

- `MEASURED`: deterministic CV measurement (geometry, color, quality).
- `OCR_DETECTED`: text extracted by OCR with confidence.
- `MODEL_INFERRED`: VLM semantic claim (always unverified until cross-validated).
- `CROSS_VALIDATED`: claim supported by independent evidence.
- `UNVERIFIED`: claim with no supporting evidence.
- `CONTRADICTED`: claim contradicted by other evidence.

### 4.2 Evidence identity

- Every evidence record has a unique `evidence_id` (UUID).
- Evidence records are immutable (frozen dataclass).
- Provenance (engine, method, model_id, source_hash, coordinate_space) is attached at creation.

### 4.3 Source attribution

- `source_type` (SourceType enum): `VLM`, `CV`, `OCR`, `METADATA`, `VIDEO_SAMPLER`.
- Every `Finding`/`Claim` has a `source_type` and optional `evidence_refs` (list of evidence IDs).

### 4.4 Confidence representation

- `confidence: float | None` — None means "not applicable" (e.g., CV geometry).
- Range: 0.0 to 1.0.
- `confidence_basis: str | None` — describes how confidence was computed (e.g., "tesseract", "model_logprob").

### 4.5 Verification lifecycle (VIRL) — CORRECTED

**Review finding:** VIRL must be clearly distinguished into four separate concerns:

1. **Response validation** (transport/model level): Did the VLM respond? Was it a timeout, transport error, empty response, or malformed JSON? These are classified by `VIRL.classify_response()` / `process_response()` into 10 terminal outcomes. This is **syntactic** — it checks whether a response was received and parsed, NOT whether the content is factually correct.

2. **Claim extraction** (syntactic): `ClaimExtractor.extract()` parses VLM output into `Claim` objects. If the VLM returns valid JSON with a summary, a claim is created. If JSON is malformed, the entire text becomes one claim. This is **parsing**, not verification.

3. **Evidence-support assessment** (cross-referencing): Does the VLM claim match any OCR text or CV measurement? This is what `EvidenceFusion` does (substring matching). A match means `cross_validated`; no match means `unverified`. This is **correlation**, not proof.

4. **Semantic verification** (human/external): Is the VLM claim factually correct? This requires human review or an independent oracle. VIRL does NOT perform semantic verification. `model_inferred` claims are NEVER automatically upgraded to `verified`.

**Key correction:** VIRL's `classify_response` classifies transport and parsing outcomes (SUCCESS_WITH_CLAIMS, EMPTY_RESPONSE, TRANSPORT_ERROR, etc.). It does NOT classify semantic correctness. The term "validation" in VIRL refers to response-level validation, not claim-level verification. Documentation must use "response validation" and "claim extraction" instead of "claim validation" to avoid confusion.

- `VIRL.process_response()` produces `InferenceResult` with `outcome` (10 possible outcomes) — these are **response-level** outcomes.
- Claims are **extracted** (syntactic) and **assessed for evidence support** (correlation), not verified.
- `to_fusion_claims()` converts to fusion-compatible format with `status: "model_inferred"`.
- VIRL is currently test-only; target: wire into production inference path (Phase D).

---

## 5. Serialization Contract

### 5.1 JSON serialization

- All domain dataclasses support `to_dict()` via `PerceptionResult.to_dict()` pattern.
- `UUID` → `str`, `datetime` → ISO 8601, `Enum` → `.value`.
- `BoundingBox`/`BBox` serializes as `{x_min, y_min, x_max, y_max, space, source_width, source_height}`.

### 5.2 API response compatibility

- `AnalysisResult` → serialized via `_result_to_dict()` (routes.py:43-74).
- `PerceptionResult` → serialized via `.to_dict()`.
- Both produce JSON-compatible dicts. No breaking changes to existing response shapes.

---

## 6. Backward Compatibility

### 6.1 Preserved interfaces

- `BoundingBox` remains available (BBox becomes alias).
- `Finding` remains available (Claim becomes alias).
- `Evidence` remains available (Provenance gains factory method).
- `AnalysisResult` remains available (PerceptionResult is additive).
- `Status` gains new values (existing COMPLETED/ERROR unchanged).

### 6.2 Migration path

1. Add new fields to existing dataclasses (additive, with defaults).
2. Add aliases in perception.py (`BBox = BoundingBox`, `Claim = Finding`).
3. Update `perception_adapter.py` to populate new fields.
4. Update tests to use canonical types (optional, old types still work).

### 6.3 Risks

- Aliasing may confuse static analysis (mypy sees `BBox` and `BoundingBox` as same type — actually beneficial).
- `Finding.status` default `MODEL_INFERRED` may not be correct for CV-sourced findings. Callers must set `status=EvidenceStatus.MEASURED` for CV findings.
- `Claim` → `Finding` alias means `Claim.statement` maps to `Finding.statement` (new field). Existing code using `Claim.statement` works. Existing code using `Finding.description` works. But mixing both may cause inconsistency.

---

*Document 04 of 10. See `05_DEFECT_CORRECTION_REGISTER.md` for the defect register.*
