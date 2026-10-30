"""Contract tests for Pydantic boundary schemas."""

from uuid import uuid4

import pytest

from uvie.domain.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    ErrorDetail,
    ErrorResponse,
    EvidenceOut,
    FindingOut,
    MediaInput,
    ModelOut,
    Options,
)


def test_media_input_valid() -> None:
    inp = MediaInput(type="local_path", value="C:/work/screen.png")
    assert inp.type == "local_path"
    assert inp.value == "C:/work/screen.png"


def test_analyze_request_defaults() -> None:
    req = AnalyzeRequest(
        task="image.analyze",
        input=MediaInput(type="local_path", value="C:/work/screen.png"),
    )
    assert req.api_version == "v1"
    assert req.question is None
    assert req.options.detail == "normal"
    assert req.options.include_ocr is False


def test_analyze_request_full() -> None:
    req = AnalyzeRequest(
        api_version="v1",
        task="image.analyze",
        input=MediaInput(type="local_path", value="C:/work/screen.png"),
        question="Describe the image.",
        options=Options(detail="high", include_ocr=True, include_layout=True),
    )
    assert req.task == "image.analyze"
    assert req.question == "Describe the image."
    assert req.options.include_colors is False


def test_analyze_response_round_trip() -> None:
    finding = FindingOut(
        finding_id=uuid4(),
        category="ui",
        label="navigation panel",
        description="Left navigation panel.",
        source_type="vlm",
        confidence=0.9,
    )
    evidence = EvidenceOut(
        evidence_id=uuid4(),
        kind="image_region",
        asset_ref=uuid4(),
        coordinates={"x_min": 0, "y_min": 0, "x_max": 100, "y_max": 100},
    )
    model = ModelOut(adapter="ollama", model_id="qwen2.5-vl:3b")
    resp = AnalyzeResponse(
        request_id=uuid4(),
        status="completed",
        task="image.analyze",
        summary="A dashboard.",
        findings=[finding],
        evidence=[evidence],
        model=model,
        timing_ms={"total": 123},
    )
    assert resp.status == "completed"
    assert resp.api_version == "v1"
    assert len(resp.findings) == 1
    assert resp.findings[0].label == "navigation panel"
    assert resp.evidence[0].kind == "image_region"
    assert resp.model.adapter == "ollama"
    assert resp.timing_ms["total"] == 123


def test_error_response() -> None:
    err = ErrorDetail(
        code="MEDIA_UNSUPPORTED",
        message="The supplied media format is not supported.",
        retryable=False,
    )
    resp = ErrorResponse(request_id=uuid4(), error=err)
    assert resp.status == "error"
    assert resp.error.code == "MEDIA_UNSUPPORTED"
    assert resp.error.retryable is False


def test_options_validation() -> None:
    with pytest.raises(Exception):
        Options(palette_size=0)
    with pytest.raises(Exception):
        Options(palette_size=100)
    opts = Options(palette_size=16)
    assert opts.palette_size == 16
