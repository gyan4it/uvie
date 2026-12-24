"""Domain enums for UVIE core types."""

from enum import StrEnum


class MediaType(StrEnum):
    IMAGE = "image"
    VIDEO = "video"
    DOCUMENT = "document"


class Task(StrEnum):
    IMAGE_ANALYZE = "image.analyze"
    IMAGE_COLORS = "image.colors"
    IMAGE_LAYOUT = "image.layout"
    IMAGE_COMPARE = "image.compare"
    DOCUMENT_ANALYZE = "document.analyze"
    VIDEO_ANALYZE = "video.analyze"
    VISUAL_QUESTION = "visual_question"


class SourceType(StrEnum):
    VLM = "vlm"
    CV = "cv"
    OCR = "ocr"
    METADATA = "metadata"
    VIDEO_SAMPLER = "video_sampler"
    UNKNOWN = "unknown"


class Status(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIAL = "partial"
    SKIPPED = "skipped"
    FAILED = "failed"
    CANCELLED = "cancelled"
    ERROR = "error"


class CoordinateSpace(StrEnum):
    PIXEL = "pixel"
    NORMALISED = "normalised"
    CROP_RELATIVE = "crop_relative"
    # C1.5: native PDF text/geometry uses PDF points, distinct from raster pixels.
    PDF_POINTS = "pdf_points"


class EvidenceStatus(StrEnum):
    MEASURED = "measured"
    OCR_DETECTED = "ocr_detected"
    MODEL_INFERRED = "model_inferred"
    CROSS_VALIDATED = "cross_validated"
    UNVERIFIED = "unverified"
    CONTRADICTED = "contradicted"


class EvidenceRelationType(StrEnum):
    """Typed relationship between evidence nodes."""

    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    DERIVED_FROM = "derived_from"
    CORROBORATES = "corroborates"
    LOCATED_IN = "located_in"
    SAME_AS = "same_as"


class ValidationSeverity(StrEnum):
    """Severity of a validation violation."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"
