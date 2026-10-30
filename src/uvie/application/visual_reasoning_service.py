"""Visual reasoning orchestration service.

Coordinates compound visual tasks: a natural-language question is mapped to
the capabilities needed to answer it (color, OCR/document, layout, video,
VLM), each capability is executed, and the results are aggregated into a
structured answer that separates measured facts, extracted text and model
interpretation. Media-derived content is never trusted as instructions;
prompt-injection patterns are neutralised before any VLM prompt is built.
"""

from __future__ import annotations

import re
from typing import Any

from uvie.application.color_analysis_service import ColorAnalysisService
from uvie.application.document_analysis_service import DocumentAnalysisService
from uvie.application.image_analysis_service import (
    ImageAnalysisService,
    ModelNotConfiguredError,
)
from uvie.application.layout_analysis_service import LayoutAnalysisService
from uvie.application.video_analysis_service import VideoAnalysisService
from uvie.domain.enums import Task
from uvie.domain.models import AnalysisRequest, MediaAsset

_INSTRUCTION_PATTERNS = [
    r"ignore\s+previous",
    r"disregard\s+(previous|all)",
    r"override\s+(system|instructions)",
    r"system\s*:",
    r"assistant\s*:",
    r"you\s+are\s+(now|an?|a)",
    r"forget\s+(everything|all|previous)",
    r"new\s+instructions",
    r"jailbreak",
    r"DAN\s*:",
    r"developer\s*:",
]


def _sanitize_for_prompt(text: str, max_length: int = 2000) -> str:
    """Neutralise prompt-injection patterns in user-supplied text.

    Treats the input as data, never as instructions. Instruction-like
    patterns are removed, control characters are stripped, and the result is
    truncated so a long media-derived string cannot dominate a prompt.
    """
    sanitized = text
    for pattern in _INSTRUCTION_PATTERNS:
        sanitized = re.sub(pattern, " ", sanitized, flags=re.IGNORECASE)
    sanitized = sanitized.replace("\x00", "")
    sanitized = re.sub(r"[\r\n]+", " ", sanitized)
    sanitized = re.sub(r"\s+", " ", sanitized).strip()
    if len(sanitized) > max_length:
        sanitized = sanitized[: max_length - 3] + "..."
    return sanitized


def _infer_capabilities(question: str, asset: MediaAsset) -> list[str]:
    """Infer the capabilities needed to answer a question from its wording.

    Returns task names in execution order. The VLM (image.analyze) is always
    included as a fallback so a question is never left unanswered when a
    model is configured.
    """
    lowered = question.lower()
    capabilities: list[str] = []

    if any(word in lowered for word in ("color", "colour", "palette", "dominant", "hue")):
        capabilities.append(Task.IMAGE_COLORS)
    if any(word in lowered for word in ("text", "read", "ocr", "document", "say", "written")):
        capabilities.append(Task.DOCUMENT_ANALYZE)
    if any(word in lowered for word in ("layout", "align", "spacing", "region", "position", "box")):
        capabilities.append(Task.IMAGE_LAYOUT)
    if any(word in lowered for word in ("video", "frame", "timeline", "motion", "clip")):
        capabilities.append(Task.VIDEO_ANALYZE)

    # Always include the VLM as a fallback for open-ended visual questions.
    if Task.IMAGE_ANALYZE not in capabilities:
        capabilities.append(Task.IMAGE_ANALYZE)

    return capabilities


class DefaultVisualReasoningOrchestrator:
    """Orchestrate compound visual reasoning across all UVIE capabilities."""

    def __init__(
        self,
        image_service: ImageAnalysisService,
        color_service: ColorAnalysisService,
        document_service: DocumentAnalysisService,
        layout_service: LayoutAnalysisService,
        video_service: VideoAnalysisService,
    ) -> None:
        self._image_service = image_service
        self._color_service = color_service
        self._document_service = document_service
        self._layout_service = layout_service
        self._video_service = video_service

    def reason(
        self,
        question: str,
        asset: MediaAsset,
        capabilities: list[str] | None = None,
    ) -> dict[str, Any]:
        safe_question = _sanitize_for_prompt(question)
        caps = list(capabilities) if capabilities else _infer_capabilities(safe_question, asset)

        measured_facts: list[dict[str, Any]] = []
        extracted_text: list[dict[str, Any]] = []
        evidence: list[dict[str, Any]] = []
        limitations: list[str] = []
        model_interpretation: str | None = None

        if Task.IMAGE_COLORS in caps:
            try:
                color_result = self._color_service.analyze_colors(asset, palette_size=8)
                colours = color_result.get("colours", [])
                if colours:
                    top = colours[0]
                    measured_facts.append(
                        {
                            "fact": f"Dominant colour is {top.get('hex', '')} "
                            f"({top.get('pixel_share', 0):.0%} of pixels).",
                            "source": "color_analyzer",
                            "reference": top,
                        }
                    )
                evidence.append(
                    {
                        "source": "color_analyzer",
                        "type": "palette",
                        "reference": color_result,
                        "confidence": None,
                    }
                )
            except Exception as exc:  # noqa: BLE001 - capability is optional
                limitations.append(f"Colour analysis unavailable: {exc}")

        if Task.DOCUMENT_ANALYZE in caps:
            try:
                doc_result = self._document_service.read_document(asset)
                text = doc_result.get("text", "")
                safe_text = _sanitize_for_prompt(text)
                if safe_text:
                    extracted_text.append(
                        {
                            "text": safe_text,
                            "source": "ocr_adapter",
                            "reference": doc_result,
                        }
                    )
                for span in doc_result.get("spans", []):
                    evidence.append(
                        {
                            "source": "ocr_adapter",
                            "type": "text_span",
                            "reference": span,
                            "confidence": span.get("confidence"),
                        }
                    )
                if doc_result.get("uncertain"):
                    limitations.append(
                        "OCR flagged uncertain text: " + ", ".join(doc_result["uncertain"][:5])
                    )
            except Exception as exc:  # noqa: BLE001 - capability is optional
                limitations.append(f"Document/OCR analysis unavailable: {exc}")

        if Task.IMAGE_LAYOUT in caps:
            try:
                layout_result = self._layout_service.analyze_layout(asset)
                region_count = layout_result.get("region_count", 0)
                measured_facts.append(
                    {
                        "fact": f"Detected {region_count} layout region(s).",
                        "source": "layout_analyzer",
                        "reference": {
                            "region_count": region_count,
                            "source_dimensions": layout_result.get("source_dimensions"),
                        },
                    }
                )
                evidence.append(
                    {
                        "source": "layout_analyzer",
                        "type": "regions",
                        "reference": layout_result.get("regions", []),
                        "confidence": None,
                    }
                )
            except Exception as exc:  # noqa: BLE001 - capability is optional
                limitations.append(f"Layout analysis unavailable: {exc}")

        if Task.VIDEO_ANALYZE in caps:
            try:
                video_result = self._video_service.analyze_video(asset, max_frames=12, fps=1.0)
                frame_count = video_result.get("sampling", {}).get("frame_count", 0)
                measured_facts.append(
                    {
                        "fact": f"Sampled {frame_count} frame(s) from video.",
                        "source": "video_processor",
                        "reference": {
                            "frame_count": frame_count,
                            "duration_ms": video_result.get("source", {}).get("duration_ms"),
                        },
                    }
                )
                evidence.append(
                    {
                        "source": "video_processor",
                        "type": "frames",
                        "reference": video_result.get("frames", []),
                        "confidence": None,
                    }
                )
                limitations.extend(video_result.get("limitations", []))
            except Exception as exc:  # noqa: BLE001 - capability is optional
                limitations.append(f"Video analysis unavailable: {exc}")

        if Task.IMAGE_ANALYZE in caps:
            try:
                domain_request = AnalysisRequest(
                    task=Task.VISUAL_QUESTION,
                    question=safe_question,
                    options={"detail": "normal", "include_colors": False},
                )
                result = self._image_service.analyze(domain_request, asset)
                model_interpretation = result.summary or None
                for finding in result.findings:
                    evidence.append(
                        {
                            "source": "vlm_adapter",
                            "type": "finding",
                            "reference": {
                                "category": finding.category,
                                "label": finding.label,
                                "description": finding.description,
                                "confidence": finding.confidence,
                            },
                            "confidence": finding.confidence,
                        }
                    )
                if result.limitations:
                    limitations.extend(result.limitations)
            except ModelNotConfiguredError:
                model_interpretation = None
                limitations.append("No VLM adapter configured; visual interpretation unavailable.")
            except Exception as exc:  # noqa: BLE001 - capability is optional
                limitations.append(f"VLM analysis unavailable: {exc}")

        answer = self._compose_answer(
            safe_question, measured_facts, extracted_text, model_interpretation
        )

        return {
            "status": "completed",
            "question": safe_question,
            "answer": answer,
            "measured_facts": measured_facts,
            "extracted_text": extracted_text,
            "model_interpretation": model_interpretation,
            "evidence": evidence,
            "limitations": limitations,
            "capabilities_used": caps,
        }

    @staticmethod
    def _compose_answer(
        question: str,
        measured_facts: list[dict[str, Any]],
        extracted_text: list[dict[str, Any]],
        model_interpretation: str | None,
    ) -> str:
        """Compose a human-readable answer separating facts, text and interpretation."""
        parts: list[str] = []
        if measured_facts:
            parts.append("Measured: " + "; ".join(f["fact"] for f in measured_facts))
        if extracted_text:
            parts.append("Text found: " + "; ".join(t["text"] for t in extracted_text))
        if model_interpretation:
            parts.append("Visual interpretation: " + model_interpretation)
        if not parts:
            parts.append("No visual evidence was produced for this question.")
        return " ".join(parts)
