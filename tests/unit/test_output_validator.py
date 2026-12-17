from uvie.application.output_validator import ModelOutputValidationError, validate_model_output
from uvie.domain.schemas import ModelOutput


def test_validate_valid_output() -> None:
    data = {"summary": "ok", "findings": ["a"], "measurements": {"x": 1}, "limitations": []}
    result = validate_model_output(data)
    assert isinstance(result, ModelOutput)
    assert result.summary == "ok"
    assert result.findings == ["a"]


def test_validate_invalid_output_raises() -> None:
    try:
        validate_model_output("not a dict")
    except ModelOutputValidationError:
        pass
    else:
        raise AssertionError("expected ModelOutputValidationError")

    try:
        validate_model_output({"findings": 123})
    except ModelOutputValidationError:
        pass
    else:
        raise AssertionError("expected ModelOutputValidationError")
