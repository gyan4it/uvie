"""Structured output validation for model adapters."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from uvie.domain.errors import MODEL_OUTPUT_INVALID, lookup_error
from uvie.domain.schemas import ModelOutput


class ModelOutputValidationError(ValueError):
    """Raised when a model output does not conform to the schema."""

    def __init__(self, reason: str) -> None:
        error = lookup_error(MODEL_OUTPUT_INVALID.code)
        self.code = error.code
        self.message = f"Model output invalid: {reason}"
        super().__init__(self.message)


def validate_model_output(data: Any) -> ModelOutput:
    """Validate and normalize raw model output into ModelOutput."""
    if not isinstance(data, dict):
        raise ModelOutputValidationError("output must be a JSON object")
    try:
        return ModelOutput.model_validate(data)
    except ValidationError as exc:
        raise ModelOutputValidationError(str(exc)) from exc
