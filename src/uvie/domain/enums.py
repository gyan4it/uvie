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


class Status(StrEnum):
    COMPLETED = "completed"
    ERROR = "error"


class CoordinateSpace(StrEnum):
    PIXEL = "pixel"
    NORMALISED = "normalised"
    CROP_RELATIVE = "crop_relative"


class EvidenceStatus(StrEnum):
    MEASURED = "measured"
    OCR_DETECTED = "ocr_detected"
    MODEL_INFERRED = "model_inferred"
    CROSS_VALIDATED = "cross_validated"
    UNVERIFIED = "unverified"
    CONTRADICTED = "contradicted"
