from uvie.application.evidence_fusion import EvidenceFusion


def test_fuse_preserves_channels() -> None:
    fusion = EvidenceFusion()
    result = fusion.fuse(
        cv_measurements=[{"name": "width", "value": 100}],
        ocr_blocks=[{"text": "hello"}],
        vlm_claims=[{"statement": "a claim"}],
    )
    data = result.to_dict()
    assert len(data["measured"]) == 1
    assert data["measured"][0]["status"] == "measured"
    assert len(data["ocr_detected"]) == 1
    assert data["ocr_detected"][0]["status"] == "ocr_detected"
    assert len(data["model_inferred"]) == 1
    assert data["model_inferred"][0]["status"] == "model_inferred"
    assert data["provenance"]["cv_count"] == 1
    assert data["provenance"]["ocr_count"] == 1
    assert data["provenance"]["vlm_count"] == 1


def test_fuse_detects_count_conflict() -> None:
    fusion = EvidenceFusion()
    result = fusion.fuse(
        ocr_blocks=[{"text": "a"}, {"text": "b"}],
        vlm_summary="There are 3 questions",
    )
    data = result.to_dict()
    assert len(data["conflicts"]) == 1
    assert data["conflicts"][0]["type"] == "count_mismatch"
    assert data["conflicts"][0]["status"] == "contradicted"


def test_fuse_no_conflict_when_counts_match() -> None:
    fusion = EvidenceFusion()
    result = fusion.fuse(
        ocr_blocks=[{"text": "a"}, {"text": "b"}],
        vlm_summary="There are 2 questions",
    )
    data = result.to_dict()
    assert data["conflicts"] == []


def test_fuse_cross_validated() -> None:
    fusion = EvidenceFusion()
    result = fusion.fuse(
        ocr_blocks=[{"text": "hello world"}],
        vlm_claims=[{"statement": "hello"}],
    )
    data = result.to_dict()
    assert len(data["cross_validated"]) == 1
