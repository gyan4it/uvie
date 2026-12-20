"""OCR adapter backed by pytesseract / Tesseract-OCR.

Tesseract is an optional external dependency; it is imported lazily so this
module loads even when Tesseract-OCR is not installed. When unavailable the
adapter reports itself as unhealthy and raises :class:`AdapterUnavailableError`
on extraction attempts.
"""

from __future__ import annotations

import os
from typing import Any

from uvie.domain.errors import ADAPTER_UNAVAILABLE, lookup_error
from uvie.domain.models import MediaAsset
from uvie.domain.ports import OCRAdapter
from uvie.intelligence.ocr.preprocessing import identity_transform, map_box_to_source


class AdapterUnavailableError(RuntimeError):
    """Raised when the OCR engine cannot be reached."""

    def __init__(self, reason: str) -> None:
        self.code = lookup_error(ADAPTER_UNAVAILABLE.code).code
        self.message = f"OCR adapter unavailable: {reason}"
        super().__init__(self.message)


class _PytesseractUnavailable:
    """Sentinel used when pytesseract is not installed."""

    def __init__(self, reason: str) -> None:
        self._reason = reason

    def image_to_data(self, *args: Any, **kwargs: Any) -> Any:  # pragma: no cover
        raise AdapterUnavailableError(self._reason)

    def image_to_string(self, *args: Any, **kwargs: Any) -> Any:  # pragma: no cover
        raise AdapterUnavailableError(self._reason)


def _load_pytesseract() -> Any:
    """Import pytesseract lazily, returning a sentinel when unavailable."""
    try:
        import pytesseract  # type: ignore[import-untyped]

        return pytesseract
    except ImportError:
        return _PytesseractUnavailable(
            "pytesseract is not installed; install pytesseract and the "
            "Tesseract-OCR binary to enable OCR."
        )


class TesseractOCRAdapter(OCRAdapter):
    """Tesseract-OCR backed document/text extraction adapter."""

    def __init__(
        self,
        language: str = "eng",
        preprocess: str = "none",
        compare_preprocessing: bool = False,
        cache_dir: str | None = None,
    ) -> None:
        self._language = language
        self._preprocess = preprocess
        self._compare_preprocessing = compare_preprocessing
        self._pytesseract = _load_pytesseract()
        # Optional content-hash cache for OCR results (deterministic: same
        # image + language + preprocessing => same output).
        self._cache = None
        if cache_dir:
            try:
                from uvie.application.cache import CacheManager

                self._cache = CacheManager(cache_dir)
            except Exception:  # noqa: BLE001 - cache is optional
                self._cache = None

    def extract(self, asset: MediaAsset) -> dict[str, Any]:
        if not asset.storage_ref or not os.path.exists(asset.storage_ref):
            raise ValueError("Asset has no readable storage reference.")

        if isinstance(self._pytesseract, _PytesseractUnavailable):
            raise AdapterUnavailableError(self._pytesseract._reason)

        # Cache check: same image + language + preprocessing => same result.
        cache_key: str | None = None
        if self._cache is not None:
            try:
                import hashlib

                digest = hashlib.sha256()
                with open(asset.storage_ref, "rb") as _f:
                    for _chunk in iter(lambda: _f.read(1024 * 1024), b""):
                        digest.update(_chunk)
                cache_key = self._cache.fingerprint(
                    digest.hexdigest(), self._language, self._preprocess
                )
                cached = self._cache.get(cache_key)
                if isinstance(cached, dict) and cached.get("engine") == "tesseract":
                    return cached
            except (OSError, Exception):  # noqa: BLE001 - cache is advisory
                cache_key = None

        preprocessing: list[str] = []
        image_input: Any = asset.storage_ref
        decision_record: dict[str, Any] | None = None
        transform: dict[str, Any] | None = None
        if self._preprocess == "adaptive":
            decision_record, image_input, transform = self._adaptive(asset)
            preprocessing = list(decision_record.get("applied") or [])
        elif self._preprocess == "basic":
            try:
                from PIL import Image, ImageOps

                with Image.open(asset.storage_ref) as opened:
                    img = ImageOps.grayscale(opened)
                    # Simple threshold to improve OCR on low-contrast scans.
                    img = img.point(lambda v: 255 if v > 128 else 0)
                    image_input = img
                    preprocessing.append("grayscale")
                    preprocessing.append("threshold_128")
            except Exception as exc:  # noqa: BLE001 - preprocessing optional
                preprocessing.append(f"preprocess_failed: {exc}")

        try:
            data = self._pytesseract.image_to_data(
                image_input, lang=self._language, output_type=self._pytesseract.Output.DICT
            )
        except Exception as exc:  # noqa: BLE001 - wrap engine failures
            if transform is not None:
                # Safe fallback: the transformed image failed, retry untouched source.
                data = self._fallback_to_source(asset, exc, preprocessing, decision_record)
                preprocessing = []
                transform = None
            else:
                raise AdapterUnavailableError(f"Tesseract extraction failed: {exc}") from exc

        # A preprocessed image that yields no text is treated as a degradation:
        # retry the original before giving up.
        if transform is not None and not any(
            (value or "").strip() for value in data.get("text", [])
        ):
            try:
                fallback_data = self._pytesseract.image_to_data(
                    asset.storage_ref,
                    lang=self._language,
                    output_type=self._pytesseract.Output.DICT,
                )
                if any((value or "").strip() for value in fallback_data.get("text", [])):
                    data = fallback_data
                    preprocessing = []
                    if decision_record is not None:
                        decision_record["fallback"] = True
                        decision_record["fallback_reason"] = (
                            "preprocessed image produced no text; original image used"
                        )
                        decision_record["applied"] = []
                        decision_record["coordinate_transform"] = identity_transform()
                    transform = None
            except Exception:  # noqa: BLE001, S110 - keep the empty preprocessed result
                pass

        raw_spans: list[dict[str, Any]] = []
        for i in range(len(data.get("text", []))):
            text = (data.get("text", [])[i] or "").strip()
            if not text:
                continue
            conf = float(data.get("conf", [])[i] or -1)
            transformed_box = [
                int(data["left"][i]),
                int(data["top"][i]),
                int(data["left"][i]) + int(data["width"][i]),
                int(data["top"][i]) + int(data["height"][i]),
            ]
            box = map_box_to_source(transformed_box, transform)
            span: dict[str, Any] = {
                "text": text,
                "confidence": conf if conf >= 0 else None,
                "confidence_basis": "tesseract",
                "box": box,
                "coordinate_space": "pixel",
                "block": int(data.get("block_num", [0])[i] or 0),
                "paragraph": int(data.get("par_num", [0])[i] or 0),
                "line": int(data.get("line_num", [0])[i] or 0),
                "word": int(data.get("word_num", [0])[i] or 0),
                "source": "ocr",
                "status": "ocr_detected" if conf >= 60 else "unverified",
            }
            if transform is not None:
                span["box_transformed"] = transformed_box
            raw_spans.append(span)
        spans = raw_spans
        full_text_parts = [span["text"] for span in spans]
        spans.sort(key=lambda s: (s["box"][1], s["box"][0]))

        # Group spans into lines for convenience.
        lines: list[dict[str, Any]] = []
        current_key: tuple[int, int, int] | None = None
        current_texts: list[str] = []
        current_box: list[int] | None = None
        for span in spans:
            key = (span["block"], span["paragraph"], span["line"])
            if key != current_key:
                if current_texts:
                    lines.append(
                        {
                            "text": " ".join(current_texts),
                            "box": current_box,
                            "status": "ocr_detected",
                        }
                    )
                current_key = key
                current_texts = [span["text"]]
                current_box = list(span["box"])
            else:
                current_texts.append(span["text"])
                if current_box:
                    current_box[2] = max(current_box[2], span["box"][2])
                    current_box[3] = max(current_box[3], span["box"][3])
        if current_texts:
            lines.append(
                {
                    "text": " ".join(current_texts),
                    "box": current_box,
                    "status": "ocr_detected",
                }
            )

        # Engine version (best-effort).
        version: str | None = None
        try:
            version = str(self._pytesseract.get_tesseract_version())
        except Exception:  # noqa: BLE001
            version = None

        comparison = self._compare_against_original(asset, transform, spans)

        result = {
            "engine": "tesseract",
            "engine_version": version,
            "language": self._language,
            "preprocessing": preprocessing,
            "preprocessing_decision": decision_record,
            "coordinate_transform": transform,
            "comparison": comparison,
            "coordinate_space": "pixel",
            "text": "\n".join(full_text_parts),
            "spans": spans,
            "lines": lines,
            "reading_order": [span["text"] for span in spans],
            "uncertain": [s["text"] for s in spans if (s["confidence"] or 0) < 60],
            "provenance": {
                "engine": "tesseract",
                "engine_version": version,
                "language": self._language,
                "preprocessing": preprocessing,
                "coordinate_space": "pixel",
            },
        }

        # Store in cache if available.
        if self._cache is not None and cache_key is not None:
            try:
                self._cache.put(cache_key, result)
            except Exception:  # noqa: BLE001, S110 - cache is advisory
                pass

        return result

    def _adaptive(self, asset: MediaAsset) -> tuple[dict[str, Any], Any, dict[str, Any] | None]:
        """Decide preprocessing from measured quality and measured skew, then apply it."""
        from uvie.intelligence.ocr.preprocessing import apply_decision, decide, estimate_skew

        try:
            from uvie.intelligence.cv.image_quality import ImageQualityAnalyzer

            quality = ImageQualityAnalyzer().analyze(asset)
        except Exception as exc:  # noqa: BLE001 - fall back to untouched source
            return (
                {
                    "needed": False,
                    "operations": [],
                    "applied": [],
                    "reasons": {"quality_unavailable": str(exc)},
                    "skipped": [],
                    "rejected_signals": [],
                    "quality": {},
                    "fallback": True,
                    "fallback_reason": str(exc),
                    "coordinate_transform": None,
                },
                asset.storage_ref,
                None,
            )

        measured_skew = estimate_skew(asset.storage_ref or "")
        decision = decide(quality, measured_skew=measured_skew)
        record = decision.to_dict()
        record["applied"] = []
        if not decision.needed:
            return record, asset.storage_ref, None

        image, applied = apply_decision(asset.storage_ref or "", decision)
        record["applied"] = list(applied.get("applied") or [])
        record["fallback"] = bool(applied.get("fallback"))
        record["fallback_reason"] = applied.get("fallback_reason")
        record["coordinate_transform"] = applied.get("coordinate_transform")
        record["source_dimensions"] = applied.get("source_dimensions")
        record["output_dimensions"] = applied.get("output_dimensions")
        record["operations_applied"] = applied.get("operations")
        transform = applied.get("coordinate_transform") if record["applied"] else None
        return record, image, transform

    def _fallback_to_source(
        self,
        asset: MediaAsset,
        error: Exception,
        preprocessing: list[str],
        decision_record: dict[str, Any] | None,
    ) -> dict[str, Any]:
        """Run OCR on the untouched original after a transformed-image failure."""
        data: dict[str, Any]
        try:
            data = self._pytesseract.image_to_data(
                asset.storage_ref,
                lang=self._language,
                output_type=self._pytesseract.Output.DICT,
            )
        except Exception as exc:  # noqa: BLE001 - both paths failed
            raise AdapterUnavailableError(
                f"Tesseract extraction failed on original and preprocessed image: {exc}"
            ) from exc

        preprocessing.clear()
        if decision_record is not None:
            decision_record["fallback"] = True
            decision_record["fallback_reason"] = f"transformed OCR failed: {error}"
            decision_record["applied"] = []
            decision_record["coordinate_transform"] = identity_transform()
        return data

    def _compare_against_original(
        self,
        asset: MediaAsset,
        transform: dict[str, Any] | None,
        spans: list[dict[str, Any]],
    ) -> dict[str, Any] | None:
        """Measure OCR output with and without preprocessing (opt-in)."""
        if not self._compare_preprocessing or transform is None:
            return None
        try:
            raw = self._pytesseract.image_to_data(
                asset.storage_ref,
                lang=self._language,
                output_type=self._pytesseract.Output.DICT,
            )
        except Exception as exc:  # noqa: BLE001 - comparison is advisory
            return {"error": str(exc)}

        original_count, original_conf = self._span_stats(raw)
        processed_count = len(spans)
        confidences = [s["confidence"] for s in spans if s["confidence"] is not None]
        processed_conf = round(sum(confidences) / len(confidences), 2) if confidences else None

        if processed_count > original_count and (
            processed_conf is not None
            and (original_conf is None or processed_conf >= original_conf)
        ):
            verdict = "improved"
        elif processed_count < original_count and (
            processed_conf is not None and (original_conf is None or processed_conf < original_conf)
        ):
            verdict = "degraded"
        elif processed_count == original_count and processed_conf == original_conf:
            verdict = "unchanged"
        else:
            verdict = "mixed"

        return {
            "basis": "measured span count and mean Tesseract confidence",
            "preprocessed": {
                "span_count": processed_count,
                "mean_confidence": processed_conf,
            },
            "original": {
                "span_count": original_count,
                "mean_confidence": original_conf,
            },
            "verdict": verdict,
        }

    @staticmethod
    def _span_stats(data: dict[str, Any]) -> tuple[int, float | None]:
        count = 0
        confidences: list[float] = []
        for index in range(len(data.get("text", []))):
            if not (data.get("text", [])[index] or "").strip():
                continue
            count += 1
            conf = float(data.get("conf", [])[index] or -1)
            if conf >= 0:
                confidences.append(conf)
        mean = round(sum(confidences) / len(confidences), 2) if confidences else None
        return count, mean

    def capabilities(self) -> dict[str, Any]:
        return {
            "adapter": "tesseract",
            "engine": "tesseract",
            "language": self._language,
            "preprocess": self._preprocess,
            "available": not isinstance(self._pytesseract, _PytesseractUnavailable),
        }

    def health_check(self) -> dict[str, Any]:
        return {
            "status": "healthy"
            if not isinstance(self._pytesseract, _PytesseractUnavailable)
            else "unavailable",
            "adapter": "tesseract",
            "engine": "tesseract",
            "language": self._language,
        }

    def close(self) -> None:
        return None
