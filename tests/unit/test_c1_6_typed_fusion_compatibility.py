from __future__ import annotations

from uvie.application.evidence_fusion import EvidenceFusion, FusedEvidence


def test_typed_fusion_round_trip_and_compatibility() -> None:
    fused = EvidenceFusion().fuse(
        cv_measurements=[
            {
                "name": "region_count",
                "value": 2,
                "entity": "page",
                "property": "regions",
            }
        ],
        ocr_blocks=[{"text": "two regions"}],
        vlm_claims=[
            {"statement": "two regions", "entity": "page", "property": "regions", "value": 2}
        ],
        video_frames=[{"timestamp_ms": 100}, {"timestamp_ms": 200}],
    )
    legacy = fused.to_legacy_dict()
    restored = FusedEvidence.from_legacy_dict(legacy)
    assert restored.to_dict() == legacy
    assert fused.to_typed() is fused
    assert EvidenceFusion().fuse_typed() == EvidenceFusion().fuse()


def test_fusion_preserves_provenance_warnings_and_partial_results() -> None:
    fused = EvidenceFusion().fuse(
        cv_measurements=[{"name": "count", "value": 1}],
        ocr_blocks=[{"text": "t"}],
        vlm_claims=[{"statement": "s"}],
    )
    assert fused.provenance["cv_count"] == 1
    assert fused.provenance["conflict_count"] == len(fused.conflicts)
    assert fused.indeterminate == []
    assert fused.measured and fused.ocr_detected and fused.model_inferred
