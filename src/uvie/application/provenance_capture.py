"""Production provenance capture helpers (Phase C1.4).

Domain :class:`~uvie.domain.perception.Provenance` is the authoritative
representation. :class:`~uvie.domain.evidence_envelope.ProvenanceRecord` and
:class:`~uvie.domain.evidence_envelope.EvidenceEnvelope` are used only for typed
serialisation / cross-subsystem exchange, never as an application transport.

Rules enforced here:
- Populate only runtime-supported identity, timing, lineage and transformations.
- Never fabricate ``model_digest``, ``adapter``, ``model_id``, ``duration_ms``,
  ``parent_evidence_ids`` or ``transformation_history``; unknown stays
  ``"unknown"`` / ``None`` / ``[]``.
- Real ``InferenceDiagnostics`` (C1.3) contribute only Phase-B-supported fields
  (``model_id``, ``duration_ms``). Reliability categories, retries, timeouts and
  claim counts stay diagnostics-only and are never turned into domain provenance.
- Parent IDs are normalised to string identities, deduplicated, ordered and never
  self-referential. Typed PerceptionGraph relationships stay in the graph.
"""

from __future__ import annotations

import contextvars
import dataclasses
import hashlib
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from uvie.application.inference_reliability import InferenceDiagnostics
from uvie.domain.enums import CoordinateSpace
from uvie.domain.evidence_envelope import (
    EvidenceEnvelope,
    EvidenceKind,
    EvidenceTier,
    ProvenanceRecord,
)
from uvie.domain.models import Evidence, Finding, MediaAsset
from uvie.domain.perception import Claim, Provenance

#: Source hashes are computed with bounded memory and bounded I/O. Inputs larger
#: than this are reported as ``source_hash=None`` (unavailable) instead of being
#: hashed for minutes on CPU-only hosts. The hash is never invented.
SOURCE_HASH_MAX_BYTES = 64 * 1024 * 1024

_current_diagnostics: contextvars.ContextVar[InferenceDiagnostics | None] = contextvars.ContextVar(
    "uvie_current_inference_diagnostics", default=None
)


# ---- C1.3 diagnostics capture (no duplicate inference) ---------------------


def diagnostics_callback() -> Callable[[InferenceDiagnostics], None]:
    """Return a request-context callback capturing C1.3 diagnostics.

    No global mutable state or shared dict is introduced: the value is bound to
    the current thread / async task context via ``ContextVar``.
    """

    def _record(diagnostics: InferenceDiagnostics) -> None:
        _current_diagnostics.set(diagnostics)

    return _record


def current_diagnostics() -> InferenceDiagnostics | None:
    """Read the diagnostics emitted for the current execution context."""
    return _current_diagnostics.get()


def bind_diagnostics() -> Callable[[], None]:
    """Start a fresh diagnostics scope; return its reset callable (call in ``finally``)."""
    token = _current_diagnostics.set(None)

    def _reset() -> None:
        _current_diagnostics.reset(token)

    return _reset


def diagnostics_provenance_fields(
    diagnostics: InferenceDiagnostics | None,
) -> dict[str, Any]:
    """Map only Phase-B-supported fields from ``InferenceDiagnostics``.

    ``outcome``, ``retry_count``, ``attempts``, ``failure_category``,
    ``recovery_outcome``, ``deadline_exceeded``, ``claim_count`` and
    ``schema_valid`` are reliability diagnostics and are deliberately NOT mapped.
    """
    if diagnostics is None:
        return {}
    fields: dict[str, Any] = {}
    if diagnostics.model_id:
        fields["model_id"] = diagnostics.model_id
    if diagnostics.duration_ms is not None and diagnostics.duration_ms >= 0:
        fields["duration_ms"] = float(diagnostics.duration_ms)
    return fields


# ---- Identity, hashing and lineage -----------------------------------------


def asset_source_hash(asset: MediaAsset, *, max_bytes: int = SOURCE_HASH_MAX_BYTES) -> str | None:
    """Return the real content hash of ``asset`` or ``None`` when unavailable.

    Uses the supplied ``asset.sha256`` when present; otherwise streams the file
    in 1 MiB chunks. Missing files, unreadable files and inputs above
    ``max_bytes`` yield ``None`` rather than a placeholder digest.
    """
    if asset.sha256:
        return str(asset.sha256)
    if not asset.storage_ref:
        return None
    path = Path(asset.storage_ref)
    try:
        if not path.is_file() or path.stat().st_size > max_bytes:
            return None
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()
    except OSError:
        return None


def normalize_parent_ids(
    parents: Iterable[Any] | None,
    *,
    self_id: Any | None = None,
) -> list[str]:
    """Deduplicate and normalise real parent evidence identities.

    Accepts ``UUID``, ``str``, or objects exposing ``str_id`` / ``claim_id`` /
    ``evidence_id``. Empty values, duplicates and ``self_id`` are removed while
    preserving order. Unknown parents are never invented.
    """
    if self_id is None:
        excluded = None
    elif isinstance(self_id, (str, UUID)):
        excluded = str(self_id)
    else:
        excluded = str(
            getattr(self_id, "str_id", None)
            or getattr(self_id, "claim_id", None)
            or getattr(self_id, "evidence_id", None)
            or ""
        )
    result: list[str] = []
    seen: set[str] = set()
    for item in parents or ():
        if item is None:
            continue
        if isinstance(item, (str, UUID)):
            parent_id = str(item)
        else:
            parent_id = str(
                getattr(item, "str_id", None)
                or getattr(item, "claim_id", None)
                or getattr(item, "evidence_id", None)
                or ""
            )
        if not parent_id or parent_id == excluded or parent_id in seen:
            continue
        seen.add(parent_id)
        result.append(parent_id)
    return result


def source_evidence(asset: MediaAsset, *, kind: str = "media_source", method: str) -> Evidence:
    """Create a real domain ``Evidence`` record for the submitted input asset.

    The UUID identity is genuine and stable for the returned object; ``str_id``
    is what ``parent_evidence_ids`` refer to. The record is emitted alongside the
    results that reference it, so lineage never points at an invented parent.
    """
    return Evidence(
        kind=kind,
        asset_ref=asset.asset_id,
        timestamp_ms=asset.duration_ms,
        method=method,
    )


def evidence_to_dict(evidence: Evidence) -> dict[str, Any]:
    """Serialise a domain ``Evidence`` record without losing UUID identity."""
    return {
        "evidence_id": evidence.str_id,
        "kind": evidence.kind,
        "asset_ref": str(evidence.asset_ref),
        "coordinates": evidence.coordinates,
        "timestamp_ms": evidence.timestamp_ms,
        "text_excerpt": evidence.text_excerpt,
        "method": evidence.method,
        "limitations": list(evidence.limitations),
        "parent_evidence_ids": normalize_parent_ids(evidence.parent_evidence_ids, self_id=evidence),
    }


def propagate_parent_ids(item: Any, parents: Iterable[Any] | None) -> Any:
    """Return a copy of an Evidence/Finding/Claim with normalised parent IDs."""
    if not isinstance(item, (Evidence, Finding, Claim)):
        return item
    own_id = getattr(item, "str_id", None) or getattr(item, "claim_id", None)
    existing = list(getattr(item, "parent_evidence_ids", []) or [])
    merged = normalize_parent_ids([*existing, *(parents or ())], self_id=own_id)
    if merged == existing:
        return item
    return dataclasses.replace(item, parent_evidence_ids=merged)


# ---- Domain Provenance construction / serialisation ------------------------


def to_coordinate_space(value: Any) -> CoordinateSpace:
    """Map a runtime coordinate-space value to the enum (fallback: PIXEL)."""
    if isinstance(value, CoordinateSpace):
        return value
    try:
        return CoordinateSpace(str(value))
    except ValueError:
        return CoordinateSpace.PIXEL


def build_provenance(
    *,
    engine: str = "unknown",
    method: str = "unknown",
    model_id: str | None = None,
    model_digest: str | None = None,
    adapter: str | None = None,
    coordinate_space: CoordinateSpace | str = CoordinateSpace.PIXEL,
    source_hash: str | None = None,
    timestamp: datetime | None = None,
    duration_ms: float | None = None,
    preprocessing: Iterable[str] | None = None,
    parent_evidence_ids: Iterable[Any] | None = None,
    transformation_history: Iterable[str] | None = None,
) -> Provenance:
    """Construct authoritative domain ``Provenance`` from real runtime values."""
    return Provenance(
        engine=engine or "unknown",
        method=method or "unknown",
        model_id=model_id or None,
        coordinate_space=to_coordinate_space(coordinate_space),
        source_hash=source_hash or None,
        timestamp=timestamp or datetime.now(UTC),
        preprocessing=[str(step) for step in preprocessing or () if step],
        model_digest=model_digest or None,
        adapter=adapter or None,
        duration_ms=float(duration_ms) if duration_ms is not None else None,
        parent_evidence_ids=normalize_parent_ids(parent_evidence_ids),
        transformation_history=[str(step) for step in transformation_history or () if step],
    )


def provenance_to_dict(provenance: Provenance | None) -> dict[str, Any] | None:
    """Serialise domain ``Provenance`` through the typed ``ProvenanceRecord``."""
    if provenance is None:
        return None
    return ProvenanceRecord.from_domain_provenance(provenance).model_dump(mode="json")


def merge_provenance_dict(
    result: dict[str, Any],
    provenance: Provenance | None,
    *,
    key: str = "provenance",
) -> dict[str, Any]:
    """Additively attach provenance to a service dict without losing existing keys."""
    output = dict(result)
    record = provenance_to_dict(provenance)
    if record is None:
        return output
    existing = output.get(key)
    if isinstance(existing, dict):
        merged = dict(record)
        # Existing service-owned provenance keys (e.g. engine_version, language)
        # remain authoritative; additive domain fields fill the remaining slots.
        merged.update(existing)
        output[key] = merged
    else:
        output[key] = record
    return output


#: Keys that C1.4 adds to a service result dictionary.
PROVENANCE_RESULT_KEYS = ("provenance", "source_evidence")


def without_provenance(result: dict[str, Any]) -> dict[str, Any]:
    """Copy a service result without its C1.4 provenance keys.

    Used only where a *historical* payload channel embeds a service result as a
    measurement value and must keep its pre-C1.4 shape. Provenance itself is
    never deleted from the service result the caller received.
    """
    return {key: value for key, value in result.items() if key not in PROVENANCE_RESULT_KEYS}


def provenance_summary(
    components: Iterable[Provenance | dict[str, Any] | None],
) -> dict[str, Any]:
    """Summarise actually captured component provenance without fabricating links."""
    records: list[dict[str, Any]] = []
    parents: list[str] = []
    for component in components:
        if component is None:
            continue
        record = component if isinstance(component, dict) else (provenance_to_dict(component) or {})
        if not record:
            continue
        records.append(record)
        parents.extend(record.get("parent_evidence_ids") or [])
    return {
        "components": records,
        "parent_evidence_ids": normalize_parent_ids(parents),
    }


def envelope_for_provenance(
    provenance: Provenance,
    *,
    observation: dict[str, Any],
    component: str = "uvie",
    tier: EvidenceTier = EvidenceTier.DETECTED,
    kind: EvidenceKind = EvidenceKind.OTHER,
    asset_id: str | None = None,
    evidence_id: Any | None = None,
    duration_ms: float | None = None,
    limitations: list[str] | None = None,
) -> EvidenceEnvelope:
    """Build a cross-subsystem ``EvidenceEnvelope`` carrying typed provenance.

    Both the legacy untyped ``provenance`` dict and the typed
    ``provenance_record`` carry the same domain values; the domain object stays
    authoritative and the envelope is never used as an application transport.
    """
    envelope = EvidenceEnvelope.from_uvie_evidence(
        subsystem_version="2.2.1",
        component=component,
        tier=tier,
        kind=kind,
        observation=observation,
        asset_id=asset_id,
        provenance=provenance_to_dict(provenance) or {},
        duration_ms=duration_ms if duration_ms is not None else provenance.duration_ms,
        limitations=limitations,
    )
    updates: dict[str, Any] = {
        "provenance_record": ProvenanceRecord.from_domain_provenance(provenance)
    }
    if evidence_id is not None:
        updates["evidence_id"] = str(evidence_id)
    return envelope.model_copy(update=updates)
