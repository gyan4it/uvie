"""Stable error taxonomy for UVIE.

Error codes are public interfaces and versioned. Each error carries a
``retryable`` flag and a safe message; internal stack traces remain in
protected logs only.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


@dataclass(frozen=True)
class UvieError:
    code: str
    message: str
    retryable: bool
    remediation: str = ""
    stage: str = ""
    job_id: str | None = None
    page_number: int | None = None


# Media errors
MEDIA_UNSUPPORTED = UvieError(
    "MEDIA_UNSUPPORTED", "The supplied media format is not supported.", False
)
MEDIA_INVALID = UvieError(
    "MEDIA_INVALID", "The supplied media file is malformed or cannot be decoded.", False
)
MEDIA_TOO_LARGE = UvieError(
    "MEDIA_TOO_LARGE", "The supplied media exceeds the configured size limit.", False
)
MEDIA_LIMIT_EXCEEDED = UvieError(
    "MEDIA_LIMIT_EXCEEDED", "A media processing limit was exceeded.", False
)
PATH_NOT_ALLOWED = UvieError(
    "PATH_NOT_ALLOWED", "The supplied path is outside the allowed input roots.", False
)

# Adapter / model errors
ADAPTER_UNAVAILABLE = UvieError(
    "ADAPTER_UNAVAILABLE", "The configured adapter is not available.", True
)
MODEL_NOT_CONFIGURED = UvieError(
    "MODEL_NOT_CONFIGURED", "No model is configured for the requested task.", False
)
MODEL_TIMEOUT = UvieError("MODEL_TIMEOUT", "The model request timed out.", True)
MODEL_OUT_OF_MEMORY = UvieError("MODEL_OUT_OF_MEMORY", "The model ran out of memory.", False)

# Task / output errors
TASK_UNSUPPORTED = UvieError("TASK_UNSUPPORTED", "The requested task is not supported.", False)
OUTPUT_SCHEMA_INVALID = UvieError(
    "OUTPUT_SCHEMA_INVALID", "The adapter output does not conform to the schema.", False
)

# Generic errors
PROCESSING_FAILED = UvieError("PROCESSING_FAILED", "Media processing failed.", False)
RATE_LIMITED = UvieError("RATE_LIMITED", "Too many requests; please retry later.", True)
INTERNAL_ERROR = UvieError("INTERNAL_ERROR", "An internal error occurred.", False)

# Phase 1 additions
INPUT_NOT_FOUND = UvieError(
    "INPUT_NOT_FOUND",
    "The supplied input was not found.",
    False,
    remediation="Verify the path and permissions.",
)
INVALID_INPUT = UvieError(
    "INVALID_INPUT",
    "The supplied input is invalid.",
    False,
    remediation="Check the file format and content.",
)
UNSUPPORTED_FORMAT = UvieError(
    "UNSUPPORTED_FORMAT",
    "The supplied format is not supported.",
    False,
    remediation="Use a supported media format.",
)
FILE_TOO_LARGE = UvieError(
    "FILE_TOO_LARGE",
    "The supplied file exceeds the size limit.",
    False,
    remediation="Reduce file size or raise the configured limit.",
)
IMAGE_DECODE_FAILED = UvieError(
    "IMAGE_DECODE_FAILED",
    "The image could not be decoded.",
    False,
    remediation="Verify the image is not corrupt.",
)
PDF_PARSE_FAILED = UvieError(
    "PDF_PARSE_FAILED",
    "The PDF could not be parsed.",
    True,
    remediation="Verify the PDF is not corrupt or password-protected.",
)
OCR_FAILED = UvieError(
    "OCR_FAILED",
    "OCR processing failed.",
    True,
    remediation="Check OCR engine availability and image quality.",
)
CV_FAILED = UvieError(
    "CV_FAILED",
    "Computer vision processing failed.",
    True,
    remediation="Retry or inspect image quality.",
)
MODEL_UNAVAILABLE = UvieError(
    "MODEL_UNAVAILABLE",
    "The model is unavailable.",
    True,
    remediation="Start the model service and retry.",
)
MODEL_OUTPUT_INVALID = UvieError(
    "MODEL_OUTPUT_INVALID",
    "The model output is invalid.",
    True,
    remediation="Retry or use a different model.",
)
QUOTA_OR_RATE_LIMIT = UvieError(
    "QUOTA_OR_RATE_LIMIT",
    "Quota or rate limit exceeded.",
    True,
    remediation="Wait and retry or reduce request rate.",
)
RESOURCE_LIMIT = UvieError(
    "RESOURCE_LIMIT",
    "A resource limit was exceeded.",
    False,
    remediation="Reduce input size or concurrency.",
)
CANCELLED = UvieError(
    "CANCELLED", "The operation was cancelled.", False, remediation="Restart the job if needed."
)


ERROR_REGISTRY: dict[str, UvieError] = {
    err.code: err
    for err in (
        MEDIA_UNSUPPORTED,
        MEDIA_INVALID,
        MEDIA_TOO_LARGE,
        MEDIA_LIMIT_EXCEEDED,
        PATH_NOT_ALLOWED,
        ADAPTER_UNAVAILABLE,
        MODEL_NOT_CONFIGURED,
        MODEL_TIMEOUT,
        MODEL_OUT_OF_MEMORY,
        TASK_UNSUPPORTED,
        OUTPUT_SCHEMA_INVALID,
        PROCESSING_FAILED,
        RATE_LIMITED,
        INTERNAL_ERROR,
        INPUT_NOT_FOUND,
        INVALID_INPUT,
        UNSUPPORTED_FORMAT,
        FILE_TOO_LARGE,
        IMAGE_DECODE_FAILED,
        PDF_PARSE_FAILED,
        OCR_FAILED,
        CV_FAILED,
        MODEL_UNAVAILABLE,
        MODEL_OUTPUT_INVALID,
        QUOTA_OR_RATE_LIMIT,
        RESOURCE_LIMIT,
        CANCELLED,
    )
}


class UvieErrorCode(StrEnum):
    """Stable error codes exposed through public interfaces."""

    MEDIA_UNSUPPORTED = "MEDIA_UNSUPPORTED"
    MEDIA_INVALID = "MEDIA_INVALID"
    MEDIA_TOO_LARGE = "MEDIA_TOO_LARGE"
    MEDIA_LIMIT_EXCEEDED = "MEDIA_LIMIT_EXCEEDED"
    PATH_NOT_ALLOWED = "PATH_NOT_ALLOWED"
    ADAPTER_UNAVAILABLE = "ADAPTER_UNAVAILABLE"
    MODEL_NOT_CONFIGURED = "MODEL_NOT_CONFIGURED"
    MODEL_TIMEOUT = "MODEL_TIMEOUT"
    MODEL_OUT_OF_MEMORY = "MODEL_OUT_OF_MEMORY"
    TASK_UNSUPPORTED = "TASK_UNSUPPORTED"
    OUTPUT_SCHEMA_INVALID = "OUTPUT_SCHEMA_INVALID"
    PROCESSING_FAILED = "PROCESSING_FAILED"
    RATE_LIMITED = "RATE_LIMITED"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    INPUT_NOT_FOUND = "INPUT_NOT_FOUND"
    INVALID_INPUT = "INVALID_INPUT"
    UNSUPPORTED_FORMAT = "UNSUPPORTED_FORMAT"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    IMAGE_DECODE_FAILED = "IMAGE_DECODE_FAILED"
    PDF_PARSE_FAILED = "PDF_PARSE_FAILED"
    OCR_FAILED = "OCR_FAILED"
    CV_FAILED = "CV_FAILED"
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
    MODEL_OUTPUT_INVALID = "MODEL_OUTPUT_INVALID"
    QUOTA_OR_RATE_LIMIT = "QUOTA_OR_RATE_LIMIT"
    RESOURCE_LIMIT = "RESOURCE_LIMIT"
    CANCELLED = "CANCELLED"


def lookup_error(code: str) -> UvieError:
    """Return the registered :class:`UvieError` for ``code``."""
    return ERROR_REGISTRY.get(code, INTERNAL_ERROR)


def make_error(
    code: str,
    message: str | None = None,
    *,
    retryable: bool | None = None,
    remediation: str | None = None,
    stage: str = "",
    job_id: str | None = None,
    page_number: int | None = None,
) -> UvieError:
    """Create a contextual copy of a registered error."""
    base = lookup_error(code)
    return UvieError(
        code=base.code,
        message=message or base.message,
        retryable=base.retryable if retryable is None else retryable,
        remediation=remediation if remediation is not None else base.remediation,
        stage=stage,
        job_id=job_id,
        page_number=page_number,
    )
