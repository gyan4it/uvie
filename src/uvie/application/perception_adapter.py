"""Adapter from legacy AnalysisResult to the versioned perception contract."""

from __future__ import annotations

from typing import Any

from uvie.domain.enums import CoordinateSpace, EvidenceStatus
from uvie.domain.models import AnalysisResult, MediaAsset
from uvie.domain.perception import (
    BBox,
    Claim,
    EngineInfo,
    Issue,
    Measurement,
    PerceptionInput,
    PerceptionPage,
    PerceptionResult,
    Provenance,
    Region,
    TextBlock,
)


def to_perception_result(
    legacy: AnalysisResult,
    asset: MediaAsset,
    *,
    job_id: str | None = None,
    engine_name: str = "uvie",
    method: str = "legacy_adapter",
) -> PerceptionResult:
    """Convert a legacy AnalysisResult into a PerceptionResult (schema 2.0)."""
    regions: list[Region] = []
    for f in legacy.findings:
        regions.append(
            Region(
                region_id=str(f.finding_id),
                region_type=f.category or "finding",
                source=str(f.source_type.value)
                if hasattr(f.source_type, "value")
                else str(f.source_type),
                method=f.label,
                status=EvidenceStatus.MODEL_INFERRED,
                confidence=f.confidence,
                evidence_refs=[str(r) for r in f.evidence_refs],
            )
        )

    text_blocks: list[TextBlock] = []
    for ev in legacy.evidence:
        if ev.text_excerpt:
            text_blocks.append(
                TextBlock(
                    block_id=str(ev.evidence_id),
                    text=ev.text_excerpt,
                    source="ocr" if ev.method and "ocr" in ev.method.lower() else "legacy",
                    engine=ev.method or "",
                    confidence=None,
                    status=EvidenceStatus.OCR_DETECTED
                    if ev.method and "ocr" in ev.method.lower()
                    else EvidenceStatus.UNVERIFIED,
                )
            )

    measurements: list[Measurement] = []
    for key, value in (legacy.measurements or {}).items():
        measurements.append(
            Measurement(
                name=key,
                value=value,
                source="legacy",
                method="legacy_measurement",
                status=EvidenceStatus.UNVERIFIED,
            )
        )

    claims: list[Claim] = []
    if legacy.summary:
        claims.append(
            Claim(
                statement=legacy.summary,
                source="model",
                status=EvidenceStatus.MODEL_INFERRED,
            )
        )

    issues: list[Issue] = [
        Issue(code="LEGACY", message=lim, severity="info", stage="adapter")
        for lim in legacy.limitations
    ]

    engines: list[EngineInfo] = []
    if legacy.model:
        engines.append(
            EngineInfo(
                name=legacy.model.adapter,
                version=legacy.model.model_id,
                status="completed",
            )
        )

    provenance = Provenance(
        engine=engine_name,
        method=method,
        model_id=legacy.model.model_id if legacy.model else None,
        source_hash=asset.sha256,
        coordinate_space=CoordinateSpace.PIXEL,
    )

    return PerceptionResult(
        job_id=job_id or str(legacy.request_id),
        input=PerceptionInput(
            name=asset.source_name,
            input_type=asset.media_type.value
            if hasattr(asset.media_type, "value")
            else str(asset.media_type),
            sha256=asset.sha256,
        ),
        page=PerceptionPage(page_number=1, width=asset.width, height=asset.height),
        regions=regions,
        text_blocks=text_blocks,
        measurements=measurements,
        claims=claims,
        issues=issues,
        engines=engines,
        status=legacy.status.value if hasattr(legacy.status, "value") else str(legacy.status),
        provenance=provenance,
    )


def ocr_to_text_blocks(ocr_result: dict[str, Any]) -> list[TextBlock]:
    """Convert OCR output into perception TextBlocks."""
    blocks: list[TextBlock] = []
    for span in ocr_result.get("spans", []):
        box = span.get("box")
        bbox = None
        if isinstance(box, (list, tuple)) and len(box) == 4:
            bbox = BBox(
                x_min=float(box[0]),
                y_min=float(box[1]),
                x_max=float(box[2]),
                y_max=float(box[3]),
                space=CoordinateSpace.PIXEL,
            )
        conf = span.get("confidence")
        status = (
            EvidenceStatus.OCR_DETECTED
            if (conf is None or conf >= 60)
            else EvidenceStatus.UNVERIFIED
        )
        blocks.append(
            TextBlock(
                text=span.get("text", ""),
                bbox=bbox,
                source="ocr",
                engine=ocr_result.get("engine", "tesseract"),
                confidence=conf,
                confidence_basis="tesseract",
                status=status,
            )
        )
    # Need BBox import
    return blocks
