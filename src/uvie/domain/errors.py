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


def lookup_error(code: str) -> UvieError:
    """Return the registered :class:`UvieError` for ``code``."""
    return ERROR_REGISTRY.get(code, INTERNAL_ERROR)
