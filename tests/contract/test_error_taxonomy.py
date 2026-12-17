"""Contract tests for the stable error taxonomy."""

from uvie.domain.errors import (
    ERROR_REGISTRY,
    INTERNAL_ERROR,
    UvieError,
    UvieErrorCode,
    lookup_error,
)


def test_error_codes_are_stable_strings() -> None:
    for code in UvieErrorCode:
        assert isinstance(code.value, str)
        assert code.value in ERROR_REGISTRY


def test_lookup_known_code() -> None:
    err = lookup_error("MEDIA_UNSUPPORTED")
    assert isinstance(err, UvieError)
    assert err.code == "MEDIA_UNSUPPORTED"
    assert err.retryable is False


def test_lookup_retryable_code() -> None:
    err = lookup_error("MODEL_TIMEOUT")
    assert err.retryable is True


def test_lookup_unknown_code_returns_internal_error() -> None:
    err = lookup_error("DOES_NOT_EXIST")
    assert err is INTERNAL_ERROR


def test_error_registry_has_expected_codes() -> None:
    expected = {
        "MEDIA_UNSUPPORTED",
        "MEDIA_INVALID",
        "MEDIA_TOO_LARGE",
        "MEDIA_LIMIT_EXCEEDED",
        "PATH_NOT_ALLOWED",
        "ADAPTER_UNAVAILABLE",
        "MODEL_NOT_CONFIGURED",
        "MODEL_TIMEOUT",
        "MODEL_OUT_OF_MEMORY",
        "TASK_UNSUPPORTED",
        "OUTPUT_SCHEMA_INVALID",
        "PROCESSING_FAILED",
        "RATE_LIMITED",
        "INTERNAL_ERROR",
        "INPUT_NOT_FOUND",
        "INVALID_INPUT",
        "UNSUPPORTED_FORMAT",
        "FILE_TOO_LARGE",
        "IMAGE_DECODE_FAILED",
        "PDF_PARSE_FAILED",
        "OCR_FAILED",
        "CV_FAILED",
        "MODEL_UNAVAILABLE",
        "MODEL_OUTPUT_INVALID",
        "QUOTA_OR_RATE_LIMIT",
        "RESOURCE_LIMIT",
        "CANCELLED",
    }
    assert set(ERROR_REGISTRY.keys()) == expected
