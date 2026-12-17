"""Tests for Phase 16.3 Workstream B — quality-driven OCR preprocessing.

Real pixels are generated (synthetic text rows, dark squares), the real
``ImageQualityAnalyzer`` and real projection-profile skew estimator run, and the
affine claim is checked against PIL itself rather than trusted.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest
from PIL import Image, ImageDraw

from uvie.domain.models import MediaAsset
from uvie.intelligence.cv.image_quality import ImageQualityAnalyzer
from uvie.intelligence.ocr.preprocessing import (
    DESKEW_THRESHOLD_DEGREES,
    SHARPEN_BLUR_THRESHOLD,
    PreprocessDecision,
    apply_decision,
    decide,
    estimate_skew,
    identity_transform,
    map_box_to_source,
    rotation_matrix,
)
from uvie.intelligence.ocr.tesseract_adapter import TesseractOCRAdapter

# --------------------------------------------------------------------------
# Synthetic pages
# --------------------------------------------------------------------------


def _text_page(path: Path, width: int = 640, height: int = 480) -> Path:
    """Horizontal 'text rows' with gaps, so a projection profile is meaningful."""
    image = Image.new("L", (width, height), 255)
    draw = ImageDraw.Draw(image)
    y = 40
    while y < height - 40:
        x = 40
        while x < width - 80:
            draw.rectangle([x, y, x + 60, y + 9], fill=0)
            x += 76
        y += 28
    image.save(path)
    return path


def _square_page(path: Path, width: int = 200, height: int = 120) -> Path:
    image = Image.new("L", (width, height), 255)
    draw = ImageDraw.Draw(image)
    draw.rectangle([20, 20, 60, 60], fill=0)
    image.save(path)
    return path


def _asset(path: Path) -> MediaAsset:
    return MediaAsset(source_name=path.name, mime_type="image/png", storage_ref=str(path))


def _quality(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "dimensions": {"width": 1200, "height": 1600},
        "blur_laplacian_variance": 4000.0,
        "brightness_mean": 243.0,
        "contrast_std": 48.0,
        "skew_angle_degrees": 0.0,
        "noise_estimate": 70.0,
        "text_readability_proxy": 0.05,
    }
    base.update(overrides)
    return base


# --------------------------------------------------------------------------
# Decision engine
# --------------------------------------------------------------------------


def test_readable_page_is_left_untouched() -> None:
    decision = decide(_quality(), measured_skew=0.25)
    assert decision.needed is False
    assert decision.operations == ()
    assert decision.reasons["none"].startswith("measured quality is readable")


def test_blur_triggers_sharpen_only() -> None:
    decision = decide(_quality(blur_laplacian_variance=24.0), measured_skew=0.0)
    assert decision.operations == ("sharpen",)
    assert "unsharp mask" in decision.reasons["sharpen"]


def test_skew_triggers_deskew_only() -> None:
    decision = decide(_quality(), measured_skew=-3.5)
    assert decision.operations == ("deskew",)
    assert "-3.50" in decision.reasons["deskew"]


def test_blur_and_skew_together_are_ordered() -> None:
    decision = decide(_quality(blur_laplacian_variance=20.0), measured_skew=4.0)
    assert decision.operations == ("deskew", "sharpen")


def test_excessive_skew_is_skipped_as_unreliable() -> None:
    decision = decide(_quality(), measured_skew=25.0)
    assert decision.operations == ()
    skipped = {item["operation"]: item["reason"] for item in decision.skipped}
    assert "safe limit" in skipped["deskew"]


def test_unknown_blur_never_triggers_sharpen() -> None:
    decision = decide(_quality(blur_laplacian_variance=None), measured_skew=0.0)
    assert decision.operations == ()


def test_threshold_boundaries_are_exact() -> None:
    # Exactly at the threshold: not below it, so no sharpen.
    assert (
        decide(
            _quality(blur_laplacian_variance=SHARPEN_BLUR_THRESHOLD),
            measured_skew=0.0,
        ).operations
        == ()
    )
    assert decide(
        _quality(blur_laplacian_variance=SHARPEN_BLUR_THRESHOLD - 0.1),
        measured_skew=0.0,
    ).operations == ("sharpen",)
    assert decide(_quality(), measured_skew=DESKEW_THRESHOLD_DEGREES).operations == ()
    assert decide(_quality(), measured_skew=DESKEW_THRESHOLD_DEGREES + 0.01).operations == (
        "deskew",
    )


def test_rejected_signals_record_the_measurements() -> None:
    decision = decide(_quality(), measured_skew=0.0)
    names = {item["signal"] for item in decision.rejected_signals}
    assert {
        "skew_angle_degrees",
        "noise_estimate",
        "autocontrast",
        "otsu_binarize",
        "median_denoise",
        "upscale",
    } <= names
    by_name = {item["signal"]: item for item in decision.rejected_signals}
    assert "3.5 deg" in by_name["skew_angle_degrees"]["reason"]
    assert by_name["skew_angle_degrees"]["replaced_by"].startswith("projection-profile")


def test_decision_serialises_without_losing_evidence() -> None:
    payload = decide(_quality(blur_laplacian_variance=20.0), measured_skew=5.0).to_dict()
    assert payload["operations"] == ["deskew", "sharpen"]
    assert payload["quality"]["skew_angle_degrees_measured"] == 5.0
    assert payload["skipped"] == []
    assert payload["rejected_signals"]


# --------------------------------------------------------------------------
# Skew estimation
# --------------------------------------------------------------------------


def test_estimate_skew_is_near_zero_on_a_straight_page(tmp_path: Path) -> None:
    assert abs(estimate_skew(str(_text_page(tmp_path / "straight.png")))) <= 0.5


def test_estimate_skew_recovers_an_applied_rotation(tmp_path: Path) -> None:
    source = _text_page(tmp_path / "base.png")
    with Image.open(source) as opened:
        rotated = opened.convert("L").rotate(4.0, resample=Image.Resampling.BICUBIC, fillcolor=255)
    path = tmp_path / "rotated.png"
    rotated.save(path)

    estimate = estimate_skew(str(path))
    # The estimator returns the rectifying angle, so it is opposite in sign.
    assert abs(estimate + 4.0) <= 0.8, estimate


def test_estimate_skew_on_blank_page_returns_zero(tmp_path: Path) -> None:
    path = tmp_path / "blank.png"
    Image.new("L", (400, 300), 255).save(path)
    assert estimate_skew(str(path)) == 0.0


def test_estimate_skew_on_missing_file_returns_zero(tmp_path: Path) -> None:
    assert estimate_skew(str(tmp_path / "nope.png")) == 0.0


# --------------------------------------------------------------------------
# Coordinate transform
# --------------------------------------------------------------------------


def test_rotation_matrix_matches_pil_rotate_exactly(tmp_path: Path) -> None:
    source = _square_page(tmp_path / "sq.png")
    with Image.open(source) as opened:
        image = opened.convert("L")
    width, height = image.size
    for angle in (3.5, -3.5, 11.0):
        reference = image.rotate(
            angle, resample=Image.Resampling.BICUBIC, fillcolor=255, center=(width / 2, height / 2)
        )
        candidate = image.transform(
            image.size,
            Image.Transform.AFFINE,
            rotation_matrix(angle, width, height),
            resample=Image.Resampling.BICUBIC,
            fillcolor=255,
        )
        difference = np.abs(
            np.asarray(reference, dtype=np.int16) - np.asarray(candidate, dtype=np.int16)
        )
        assert difference.max() == 0, f"angle {angle} differed by {difference.max()}"


def test_map_box_identity_is_unchanged() -> None:
    assert map_box_to_source([10, 20, 30, 40], identity_transform()) == [10, 20, 30, 40]
    assert map_box_to_source([10, 20, 30, 40], None) == [10, 20, 30, 40]


def test_map_box_returns_source_coordinates_after_deskew(tmp_path: Path) -> None:
    """A rotated marker's detected box must map back onto the source marker.

    A centre-symmetric marker is used so rotation about the image centre
    preserves both its centroid and its expected expanded extent exactly.
    """
    source = tmp_path / "sq.png"
    image = Image.new("L", (160, 160), 255)
    ImageDraw.Draw(image).rectangle([60, 60, 100, 100], fill=0)
    image.save(source)
    width, height = image.size
    angle = 8.0
    matrix = rotation_matrix(angle, width, height)
    rotated = image.transform(
        image.size,
        Image.Transform.AFFINE,
        matrix,
        resample=Image.Resampling.BICUBIC,
        fillcolor=255,
    )

    ys, xs = np.nonzero(np.asarray(rotated) < 128)
    detected = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
    transform = {
        "type": "affine_output_to_source",
        "scale": 1.0,
        "affine_output_to_source": list(matrix),
        "exact": True,
    }
    mapped = map_box_to_source(detected, transform)

    # Centroid is rotation-invariant: the square is centred on (80, 80).
    mapped_centre = ((mapped[0] + mapped[2]) / 2, (mapped[1] + mapped[3]) / 2)
    assert abs(mapped_centre[0] - 80) <= 1.5, mapped
    assert abs(mapped_centre[1] - 80) <= 1.5, mapped

    # A 41 px square rotated by 8 deg has an axis-aligned half-extent of
    # 20 * (cos + sin) = 22.6 px, so the expected box is 57.4 .. 102.6.
    for value, expected in zip(mapped, (57, 57, 103, 103), strict=True):
        assert abs(value - expected) <= 3, f"{mapped} vs (57, 57, 103, 103)"


# --------------------------------------------------------------------------
# Applying a decision
# --------------------------------------------------------------------------


def test_no_operations_returns_the_original_path(tmp_path: Path) -> None:
    source = _text_page(tmp_path / "page.png")
    image, record = apply_decision(str(source), PreprocessDecision())
    assert image == str(source)
    assert record["applied"] == []
    assert record["coordinate_transform"]["type"] == "affine_output_to_source"


def test_sharpen_preserves_dimensions_and_reports_the_filter(tmp_path: Path) -> None:
    source = _text_page(tmp_path / "page.png")
    decision = PreprocessDecision(operations=("sharpen",), quality={})
    image, record = apply_decision(str(source), decision)
    assert record["fallback"] is False
    assert record["applied"] == ["sharpen"]
    assert record["source_dimensions"] == record["output_dimensions"]
    assert record["operations"][0]["filter"] == "unsharp_mask"
    assert image.size == (
        record["output_dimensions"]["width"],
        record["output_dimensions"]["height"],
    )
    with Image.open(source) as untouched:
        assert untouched.size == image.size  # original file untouched


def test_deskew_reports_rotation_and_keeps_size(tmp_path: Path) -> None:
    source = _text_page(tmp_path / "page.png")
    decision = PreprocessDecision(
        operations=("deskew",), quality={"skew_angle_degrees_measured": -3.5}
    )
    image, record = apply_decision(str(source), decision)
    assert record["applied"] == ["deskew"]
    assert record["operations"][0]["angle_degrees"] == -3.5
    assert record["coordinate_transform"]["rotation_degrees"] == -3.5
    assert (
        record["source_dimensions"] == record["output_dimensions"] == {"width": 640, "height": 480}
    )


def test_failed_preprocessing_falls_back_to_the_original(tmp_path: Path) -> None:
    broken = tmp_path / "not_an_image.png"
    broken.write_text("this is not a png", encoding="utf-8")
    decision = PreprocessDecision(operations=("sharpen",), quality={})
    image, record = apply_decision(str(broken), decision)
    assert image == str(broken)
    assert record["fallback"] is True
    assert record["applied"] == []
    assert record["fallback_reason"]


# --------------------------------------------------------------------------
# Adapter integration
# --------------------------------------------------------------------------


class _FakeOutput:
    DICT = "dict"


class _FakePytesseract:
    Output = _FakeOutput

    def __init__(self, text: str = "Hello", conf: str = "95.0") -> None:
        self.calls: list[Any] = []
        self._text = text
        self._conf = conf

    def get_tesseract_version(self) -> str:
        return "5.4.0"

    def image_to_data(self, source: Any, lang: str, output_type: Any) -> dict[str, list[Any]]:
        self.calls.append(source)
        if self._text == "":
            return {
                "text": [""],
                "conf": ["-1"],
                "left": [0],
                "top": [0],
                "width": [0],
                "height": [0],
                "block_num": [0],
                "par_num": [0],
                "line_num": [0],
                "word_num": [0],
            }
        return {
            "text": [self._text],
            "conf": [self._conf],
            "left": [30],
            "top": [40],
            "width": [50],
            "height": [12],
            "block_num": [1],
            "par_num": [1],
            "line_num": [1],
            "word_num": [1],
        }


def _adapter(monkeypatch: pytest.MonkeyPatch, fake: Any, **kwargs: Any) -> TesseractOCRAdapter:
    import uvie.intelligence.ocr.tesseract_adapter as module

    monkeypatch.setattr(module, "_load_pytesseract", lambda: fake)
    return TesseractOCRAdapter(language="eng", **kwargs)


class _EmptyOnImagePytesseract(_FakePytesseract):
    """Returns no text for in-memory PIL input, real text for a file path."""

    def image_to_data(self, image: Any, lang: str, output_type: Any) -> dict[str, list[Any]]:
        self.calls.append(image)
        if not isinstance(image, str):
            return {
                "text": [""],
                "conf": ["-1"],
                "left": [0],
                "top": [0],
                "width": [0],
                "height": [0],
                "block_num": [0],
                "par_num": [0],
                "line_num": [0],
                "word_num": [0],
            }
        return _FakePytesseract.image_to_data(self, image, lang, output_type)


def test_adaptive_leaves_a_readable_page_untouched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _text_page(tmp_path / "page.png")
    fake = _FakePytesseract()
    adapter = _adapter(monkeypatch, fake, preprocess="adaptive")

    result = adapter.extract(_asset(source))

    assert result["preprocessing"] == []
    assert fake.calls == [str(source)], "readable page must go to Tesseract untouched"
    decision = result["preprocessing_decision"]
    assert decision["needed"] is False
    assert decision["rejected_signals"]
    assert result["spans"][0]["box"] == [30, 40, 80, 52]
    assert "box_transformed" not in result["spans"][0]


def test_adaptive_applies_deskew_and_maps_boxes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _text_page(tmp_path / "rotated.png")
    with Image.open(source) as opened:
        opened.convert("L").rotate(4.0, resample=Image.Resampling.BICUBIC, fillcolor=255).save(
            source
        )
    fake = _FakePytesseract()
    adapter = _adapter(monkeypatch, fake, preprocess="adaptive")

    result = adapter.extract(_asset(source))

    assert result["preprocessing"] == ["deskew"]
    decision = result["preprocessing_decision"]
    assert decision["applied"] == ["deskew"]
    assert decision["coordinate_transform"]["rotation_degrees"] != 0.0
    span = result["spans"][0]
    assert span["box_transformed"] == [30, 40, 80, 52]
    assert span["box"] != span["box_transformed"], "deskewed box must be mapped back"
    assert result["coordinate_transform"]["exact"] is True


def test_adaptive_falls_back_when_preprocessing_yields_no_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _text_page(tmp_path / "rotated.png")
    with Image.open(source) as opened:
        opened.convert("L").rotate(4.0, resample=Image.Resampling.BICUBIC, fillcolor=255).save(
            source
        )

    fake = _EmptyOnImagePytesseract()
    adapter = _adapter(monkeypatch, fake, preprocess="adaptive")

    result = adapter.extract(_asset(source))

    decision = result["preprocessing_decision"]
    assert decision["fallback"] is True
    assert "no text" in decision["fallback_reason"]
    assert decision["applied"] == []
    assert result["preprocessing"] == []
    assert result["text"] == "Hello"
    assert "box_transformed" not in result["spans"][0]


def test_adaptive_records_a_comparison_when_requested(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _text_page(tmp_path / "rotated.png")
    with Image.open(source) as opened:
        opened.convert("L").rotate(4.0, resample=Image.Resampling.BICUBIC, fillcolor=255).save(
            source
        )
    fake = _FakePytesseract()
    adapter = _adapter(monkeypatch, fake, preprocess="adaptive", compare_preprocessing=True)

    result = adapter.extract(_asset(source))

    comparison = result["comparison"]
    assert comparison["basis"].startswith("measured span count")
    assert comparison["verdict"] in {"improved", "degraded", "unchanged", "mixed"}
    assert comparison["preprocessed"]["span_count"] == 1
    assert comparison["original"]["span_count"] == 1


def test_basic_preprocessing_contract_is_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _text_page(tmp_path / "page.png")
    fake = _FakePytesseract()
    adapter = _adapter(monkeypatch, fake, preprocess="basic")

    result = adapter.extract(_asset(source))

    assert result["preprocessing"] == ["grayscale", "threshold_128"]
    assert result["preprocessing_decision"] is None
    assert result["coordinate_transform"] is None
    assert result["text"] == "Hello"


def test_analyzer_quality_keys_feed_the_decision(tmp_path: Path) -> None:
    """Guard the contract between ImageQualityAnalyzer and decide()."""
    source = _text_page(tmp_path / "page.png")
    quality = ImageQualityAnalyzer().analyze(_asset(source))

    decision = decide(quality, measured_skew=estimate_skew(str(source)))

    assert decision.quality["width"] == 640
    assert set(decision.quality) >= {
        "blur_laplacian_variance",
        "brightness_mean",
        "contrast_std",
        "skew_angle_degrees_measured",
        "noise_estimate",
        "text_readability_proxy",
    }
