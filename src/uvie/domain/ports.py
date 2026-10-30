"""Adapter and service ports (interfaces).

The domain layer defines these protocols. Infrastructure adapters implement
them; domain and application code never import vendor SDKs directly.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from .models import (
    AnalysisRequest,
    AnalysisResult,
    MediaAsset,
    ModelObservation,
)


@runtime_checkable
class VisionModelAdapter(Protocol):
    """Replaceable VLM inference adapter."""

    def capabilities(self) -> dict[str, Any]:
        """Return adapter capabilities and supported tasks."""

    def health_check(self) -> dict[str, Any]:
        """Return adapter health status."""

    def analyze_image(
        self, asset: MediaAsset, question: str, options: dict[str, Any]
    ) -> ModelObservation:
        """Run semantic image analysis and return a provider-neutral observation."""

    def analyze_video(
        self, asset: MediaAsset, question: str, options: dict[str, Any]
    ) -> ModelObservation:
        """Run video question answering over sampled frames (optional)."""

    def close(self) -> None:
        """Release adapter resources."""


@runtime_checkable
class ImageProcessor(Protocol):
    """Decode, validate and prepare images for inference."""

    def decode(self, path: str) -> MediaAsset:
        """Validate content signature and decode an image into a MediaAsset."""

    def extract_metadata(self, asset: MediaAsset) -> dict[str, Any]:
        """Extract dimensions, orientation and metadata."""

    def prepare_model_input(
        self, asset: MediaAsset, max_dimension: int
    ) -> tuple[MediaAsset, dict[str, Any]]:
        """Create bounded model input and the original-to-crop transform."""


@runtime_checkable
class VideoProcessor(Protocol):
    """Probe and extract bounded frames from video."""

    def probe(self, path: str) -> MediaAsset:
        """Probe codec, dimensions, FPS and duration."""

    def extract_frames(self, asset: MediaAsset, max_frames: int, fps: float) -> list[MediaAsset]:
        """Extract a bounded set of frames with preserved timestamps."""

    def cleanup(self, asset: MediaAsset) -> None:
        """Remove temporary frames."""


@runtime_checkable
class ColorAnalyzer(Protocol):
    """Deterministic colour palette extraction."""

    def analyze(self, asset: MediaAsset, palette_size: int) -> dict[str, Any]:
        """Return dominant colours as RGB/HEX/HSV with pixel share."""


@runtime_checkable
class LayoutAnalyzer(Protocol):
    """Deterministic geometry and layout cues."""

    def analyze(self, asset: MediaAsset) -> dict[str, Any]:
        """Return candidate regions, contours, edges and alignment cues."""


@runtime_checkable
class OCRAdapter(Protocol):
    """Replaceable OCR / document extraction adapter."""

    def extract(self, asset: MediaAsset) -> dict[str, Any]:
        """Extract text spans, region boxes and reading order."""


@runtime_checkable
class TaskRouter(Protocol):
    """Resolve a requested task to required capabilities and select an adapter."""

    def route(self, request: AnalysisRequest) -> str:
        """Return the adapter name capable of handling ``request``."""

    def supports(self, task: str) -> bool:
        """Return True if the task is supported by a configured adapter."""


@runtime_checkable
class ResultNormalizer(Protocol):
    """Map adapter observations into stable AnalysisResult objects."""

    def normalize(self, request: AnalysisRequest, observation: ModelObservation) -> AnalysisResult:
        """Normalize an observation into an AnalysisResult."""


@runtime_checkable
class VisualReasoningOrchestrator(Protocol):
    """Orchestrate compound visual reasoning across CV, OCR, layout, video and VLM."""

    def reason(
        self,
        question: str,
        asset: MediaAsset,
        capabilities: list[str] | None,
    ) -> dict[str, Any]:
        """Run selected capabilities and aggregate evidence into a structured answer."""
