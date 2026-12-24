"""Phase C1.3: VIRL production integration at the common VLM boundary.

All tests use injected fakes (no network, no model download). They verify that
one existing adapter is wrapped with conservative bounded retries, deadline and
cancellation accounting, ClaimExtractor validation, claim provenance and safe
structured diagnostics, without changing public result contracts.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from pathlib import Path
from typing import Any

import httpx
import pytest
from PIL import Image

from uvie.adapters.models.ollama_adapter import (
    AdapterUnavailableError,
    ModelNotConfiguredError,
    ModelTimeoutError,
)
from uvie.application.inference_reliability import (
    InferenceDiagnostics,
    ReliabilityPolicy,
    ReliableVisionAdapter,
    VIRLInferenceError,
    classify_exception,
)
from uvie.application.virl import InferenceOutcome, VisionInferenceReliabilityLayer
from uvie.domain.models import MediaAsset, ModelObservation

VALID_JSON = '{"summary": "A blue chart", "claims": [{"statement": "A blue chart is visible"}]}'
MALFORMED_JSON = '{"claims": [{"statement": ""}]}'


class FakeAdapter:
    """Deterministic VLM adapter that records every provider call."""

    def __init__(self, outcomes: list[Any], delay_seconds: float = 0.0) -> None:
        self._outcomes = list(outcomes)
        self._delay_seconds = delay_seconds
        self.calls: list[tuple[MediaAsset, str, dict[str, Any]]] = []
        self.closed = False

    def capabilities(self) -> dict[str, Any]:
        return {"adapter": "fake", "model_id": "fake-vlm:1"}

    def cache_identity(self) -> dict[str, Any]:
        return {"adapter": "fake", "model_id": "fake-vlm:1", "model_digest": "sha256:fake"}

    def health_check(self) -> dict[str, Any]:
        return {"status": "healthy", "adapter": "fake"}

    def analyze_image(
        self, asset: MediaAsset, question: str, options: dict[str, Any]
    ) -> ModelObservation:
        self.calls.append((asset, question, options))
        if self._delay_seconds > 0:
            time.sleep(self._delay_seconds)
        outcome = self._outcomes.pop(0) if len(self._outcomes) > 1 else self._outcomes[0]
        if isinstance(outcome, BaseException):
            raise outcome
        return ModelObservation(summary=outcome, model_id="fake-vlm:1", runtime="fake")

    def analyze_video(
        self, asset: MediaAsset, question: str, options: dict[str, Any]
    ) -> ModelObservation:
        return ModelObservation(summary="video", model_id="fake-vlm:1")

    def close(self) -> None:
        self.closed = True


def _asset(tmp_path: Path, *, sha256: str | None = "abc") -> MediaAsset:
    path = tmp_path / "sample.png"
    Image.new("RGB", (8, 8), "blue").save(path)
    return MediaAsset(source_name="sample.png", storage_ref=str(path), sha256=sha256)


def _reliable(
    outcomes: list[Any],
    policy: ReliabilityPolicy | None = None,
    on_diagnostics: Any = None,
    delay_seconds: float = 0.0,
) -> tuple[ReliableVisionAdapter, FakeAdapter, list[InferenceDiagnostics]]:
    fake = FakeAdapter(outcomes, delay_seconds=delay_seconds)
    records: list[InferenceDiagnostics] = []
    callback = on_diagnostics or records.append
    virl = VisionInferenceReliabilityLayer(model_id="fake-vlm:1", timeout_seconds=180.0)
    return (
        ReliableVisionAdapter(fake, virl=virl, policy=policy, on_diagnostics=callback),
        fake,
        records,
    )


# ---- A. Policy bounds and exception classification --------------------------


def test_policy_clamps_bounds_and_backoff() -> None:
    policy = ReliabilityPolicy(
        max_retries=99,
        backoff_base_seconds=10.0,
        backoff_max_seconds=99.0,
        inference_timeout_seconds=0.0,
        overall_deadline_seconds=-1.0,
    )
    assert policy.max_retries == 3
    assert policy.backoff_max_seconds == 5.0
    assert policy.inference_timeout_seconds >= 0.001
    assert policy.overall_deadline_seconds >= 0.001
    assert policy.backoff_seconds(1) == 5.0
    assert policy.backoff_seconds(10) == 5.0
    assert "cancellation_check" not in repr(policy)


@pytest.mark.parametrize(
    ("exc", "expected_code", "expected_outcome"),
    [
        (
            AdapterUnavailableError("ollama", "secret://token"),
            "ADAPTER_UNAVAILABLE",
            InferenceOutcome.FAILED_TRANSPORT,
        ),
        (
            ModelTimeoutError("http://host?api_key=SECRET"),
            "MODEL_TIMEOUT",
            InferenceOutcome.FAILED_TIMEOUT,
        ),
        (
            ModelNotConfiguredError("sample.png"),
            "MODEL_NOT_CONFIGURED",
            InferenceOutcome.FAILED_MODEL,
        ),
        (httpx.TimeoutException("timed out"), "MODEL_TIMEOUT", InferenceOutcome.FAILED_TIMEOUT),
        (
            httpx.RequestError("connect failed"),
            "ADAPTER_UNAVAILABLE",
            InferenceOutcome.FAILED_TRANSPORT,
        ),
        (
            httpx.HTTPStatusError(
                "503",
                request=httpx.Request("POST", "http://127.0.0.1"),
                response=httpx.Response(503),
            ),
            "MODEL_UNAVAILABLE",
            InferenceOutcome.FAILED_TRANSPORT,
        ),
        (
            httpx.HTTPStatusError(
                "429",
                request=httpx.Request("POST", "http://127.0.0.1"),
                response=httpx.Response(429),
            ),
            "RATE_LIMITED",
            InferenceOutcome.FAILED_TRANSPORT,
        ),
        (
            httpx.HTTPStatusError(
                "400",
                request=httpx.Request("POST", "http://127.0.0.1"),
                response=httpx.Response(400),
            ),
            "ADAPTER_UNAVAILABLE",
            InferenceOutcome.FAILED_MODEL,
        ),
        (RuntimeError("C:/secret/path"), "INTERNAL_ERROR", InferenceOutcome.FAILED_MODEL),
        (ValueError("bad input"), "INVALID_ARGUMENT", InferenceOutcome.FAILED_SCHEMA),
    ],
)
def test_classify_exception_uses_taxonomy_without_leaking_text(
    exc: Exception, expected_code: str, expected_outcome: InferenceOutcome
) -> None:
    code, outcome, _ = classify_exception(exc)
    assert code == expected_code
    assert outcome == expected_outcome
    error = VIRLInferenceError(
        code,
        outcome,
        InferenceDiagnostics(
            model_id="m",
            outcome=outcome.value,
            duration_ms=0.0,
            timeout_occurred=False,
            retry_count=0,
            attempts=1,
            failure_category=code,
            recovery_outcome="permanent_failure",
            deadline_exceeded=False,
        ),
    )
    assert "SECRET" not in error.message
    assert "secret" not in error.message
    assert "C:/secret/path" not in error.message


# ---- B. Bounded retry, response validation and provenance -------------------


def test_transient_transport_failure_retries_once_and_recovers(tmp_path: Path) -> None:
    policy = ReliabilityPolicy(max_retries=1, backoff_base_seconds=0.0)
    reliable, fake, records = _reliable(
        [AdapterUnavailableError("ollama", "transient"), VALID_JSON], policy=policy
    )
    observation = reliable.analyze_image(_asset(tmp_path), "Describe", {})
    assert observation.summary == VALID_JSON
    assert len(fake.calls) == 2
    assert [r.retry_count for r in records] == [0, 1]
    assert [r.attempts for r in records] == [1, 2]
    assert records[-1].recovery_outcome == "recovered_after_retry"
    assert records[-1].failure_category == "NONE"
    assert records[-1].outcome == InferenceOutcome.SUCCESS_WITH_CLAIMS.value
    assert records[-1].schema_valid is True
    assert records[-1].claim_count == 1


def test_transient_timeout_retries_with_timeout_diagnostics(tmp_path: Path) -> None:
    policy = ReliabilityPolicy(max_retries=1, backoff_base_seconds=0.0)
    reliable, fake, records = _reliable([ModelTimeoutError("deadline"), VALID_JSON], policy=policy)
    reliable.analyze_image(_asset(tmp_path), "Describe", {})
    assert len(fake.calls) == 2
    assert records[0].timeout_occurred is True
    assert records[0].outcome == InferenceOutcome.FAILED_TIMEOUT.value
    assert records[1].timeout_occurred is True
    assert records[1].recovery_outcome == "recovered_after_retry"


def test_retry_exhaustion_preserves_original_failure_classification(tmp_path: Path) -> None:
    policy = ReliabilityPolicy(max_retries=2, backoff_base_seconds=0.0)
    reliable, fake, records = _reliable([AdapterUnavailableError("ollama", "down")], policy=policy)
    with pytest.raises(VIRLInferenceError) as exc_info:
        reliable.analyze_image(_asset(tmp_path), "Describe", {})
    assert exc_info.value.code == "ADAPTER_UNAVAILABLE"
    assert exc_info.value.outcome == InferenceOutcome.FAILED_TRANSPORT
    assert exc_info.value.retryable is True
    assert exc_info.value.diagnostics.retry_count == 2
    assert exc_info.value.diagnostics.attempts == 3
    assert exc_info.value.diagnostics.recovery_outcome == "exhausted_retries"
    assert len(fake.calls) == 3
    assert records[-1].recovery_outcome == "exhausted_retries"


def test_zero_retries_allows_single_attempt(tmp_path: Path) -> None:
    reliable, fake, records = _reliable(
        [AdapterUnavailableError("ollama", "down")],
        policy=ReliabilityPolicy(max_retries=0),
    )
    with pytest.raises(VIRLInferenceError) as exc_info:
        reliable.analyze_image(_asset(tmp_path), "Describe", {})
    assert len(fake.calls) == 1
    assert exc_info.value.diagnostics.retry_count == 0


@pytest.mark.parametrize(
    "failure",
    [
        ModelNotConfiguredError("sample.png"),
        VIRLInferenceError(
            "RESOURCE_LIMIT",
            InferenceOutcome.FAILED_MODEL,
            InferenceDiagnostics(
                model_id="m",
                outcome="FAILED_MODEL",
                duration_ms=0.0,
                timeout_occurred=False,
                retry_count=0,
                attempts=1,
                failure_category="RESOURCE_LIMIT",
                recovery_outcome="permanent_failure",
                deadline_exceeded=False,
            ),
        ),
        RuntimeError("unexpected"),
    ],
)
def test_permanent_failures_are_never_retried(tmp_path: Path, failure: Exception) -> None:
    reliable, fake, records = _reliable(
        [failure], policy=ReliabilityPolicy(max_retries=3, backoff_base_seconds=0.0)
    )
    with pytest.raises(VIRLInferenceError) as exc_info:
        reliable.analyze_image(_asset(tmp_path), "Describe", {})
    assert len(fake.calls) == 1
    assert exc_info.value.diagnostics.retry_count == 0
    assert exc_info.value.diagnostics.recovery_outcome == "permanent_failure"
    assert records[-1].attempts == 1


def test_empty_response_retried_bounded_then_fails_with_schema_code(tmp_path: Path) -> None:
    reliable, fake, records = _reliable(
        [""], policy=ReliabilityPolicy(max_retries=1, backoff_base_seconds=0.0)
    )
    with pytest.raises(VIRLInferenceError) as exc_info:
        reliable.analyze_image(_asset(tmp_path), "Describe", {})
    assert exc_info.value.code == "OUTPUT_SCHEMA_INVALID"
    assert exc_info.value.outcome == InferenceOutcome.FAILED_EMPTY_RESPONSE
    assert len(fake.calls) == 2
    assert records[-1].retry_count == 1
    assert records[-1].schema_valid is False


def test_malformed_response_never_retried_or_promoted_to_fact(tmp_path: Path) -> None:
    reliable, fake, records = _reliable(
        [MALFORMED_JSON], policy=ReliabilityPolicy(max_retries=3, backoff_base_seconds=0.0)
    )
    with pytest.raises(VIRLInferenceError) as exc_info:
        reliable.analyze_image(_asset(tmp_path), "Describe", {})
    assert exc_info.value.code == "OUTPUT_SCHEMA_INVALID"
    assert len(fake.calls) == 1
    assert records[-1].claim_count == 0
    assert records[-1].schema_valid is False


def test_model_claims_are_diagnostics_only_and_never_become_evidence(tmp_path: Path) -> None:
    reliable, _, records = _reliable([VALID_JSON])
    observation = reliable.analyze_image(_asset(tmp_path), "Describe", {})
    # Original observation contract preserved verbatim.
    assert observation.summary == VALID_JSON
    assert observation.findings == []
    assert observation.evidence == []
    assert records[-1].claim_count == 1
    assert records[-1].schema_valid is True
    virl_result = reliable.virl.process_response(
        reliable.virl.build_request(_asset(tmp_path)), VALID_JSON, 1.0
    )
    assert virl_result.claims[0]["source"] == "model"
    assert virl_result.claims[0]["status"] == "model_inferred"
    fusion = reliable.virl.to_fusion_claims(virl_result)
    assert fusion[0]["source"] == "model"
    assert fusion[0]["status"] == "model_inferred"


def test_adapter_delegation_and_bounded_request_digest(tmp_path: Path) -> None:
    reliable, fake, _ = _reliable([VALID_JSON])
    asset = _asset(tmp_path, sha256=None)
    assert reliable.capabilities() == fake.capabilities()
    assert reliable.cache_identity() == fake.cache_identity()
    assert reliable.health_check() == fake.health_check()
    assert reliable.model_id == "fake-vlm:1"
    assert reliable.analyze_video(asset, "q", {}).summary == "video"
    reliable.close()
    assert fake.closed is True

    request_asset = reliable._asset_for_request(asset)
    expected = hashlib.sha256(Path(str(asset.storage_ref)).read_bytes()).hexdigest()
    assert request_asset.sha256 == expected
    assert asset.sha256 is None  # original input never mutated


# ---- C. Deadline, cancellation and safe diagnostics -------------------------


def test_deadline_stops_retry_and_preserves_original_code(tmp_path: Path) -> None:
    # Zero-overhead backoff and a tiny deadline: after the first failure the
    # deadline is already spent, so no second attempt is allowed.
    policy = ReliabilityPolicy(
        max_retries=3, backoff_base_seconds=0.0, overall_deadline_seconds=0.001
    )
    reliable, fake, records = _reliable(
        [AdapterUnavailableError("ollama", "down")], policy=policy, delay_seconds=0.02
    )
    with pytest.raises(VIRLInferenceError) as exc_info:
        reliable.analyze_image(_asset(tmp_path), "Describe", {})
    assert exc_info.value.code == "ADAPTER_UNAVAILABLE"
    assert exc_info.value.diagnostics.deadline_exceeded is True
    assert len(fake.calls) == 1
    assert records[-1].recovery_outcome == "deadline_exceeded"


def test_cancellation_check_stops_before_next_attempt(tmp_path: Path) -> None:
    cancelled = False

    def cancel_after_first_call() -> bool:
        return cancelled

    def flip() -> None:
        nonlocal cancelled
        cancelled = True

    fake = FakeAdapter([AdapterUnavailableError("ollama", "down"), VALID_JSON])
    original = fake.analyze_image
    calls = 0

    def counted(*args: Any, **kwargs: Any) -> ModelObservation:
        nonlocal calls
        calls += 1
        if calls == 1:
            flip()
        return original(*args, **kwargs)

    fake.analyze_image = counted  # type: ignore[method-assign]
    reliable = ReliableVisionAdapter(
        fake,
        policy=ReliabilityPolicy(
            max_retries=3, backoff_base_seconds=0.0, cancellation_check=cancel_after_first_call
        ),
    )
    with pytest.raises(asyncio.CancelledError):
        reliable.analyze_image(_asset(tmp_path), "Describe", {})
    assert len(fake.calls) == 1


def test_cancellation_from_adapter_is_not_retried(tmp_path: Path) -> None:
    reliable, fake, records = _reliable(
        [KeyboardInterrupt()], policy=ReliabilityPolicy(max_retries=3, backoff_base_seconds=0.0)
    )
    with pytest.raises(KeyboardInterrupt):
        reliable.analyze_image(_asset(tmp_path), "Describe", {})
    assert len(fake.calls) == 1
    assert records[-1].outcome == InferenceOutcome.CANCELLED.value
    assert records[-1].recovery_outcome == "cancelled"


def test_diagnostics_are_structured_and_free_of_sensitive_values(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    records: list[InferenceDiagnostics] = []
    reliable, _, _ = _reliable([VALID_JSON], on_diagnostics=records.append)
    credential_marker = "sk-super-secret-token"
    with caplog.at_level(logging.INFO, logger="uvie.application.inference_reliability"):
        reliable.analyze_image(_asset(tmp_path), f"question with {credential_marker}", {})
    assert len(records) == 1
    payload = records[0].to_dict()
    assert set(payload) == {
        "model_id",
        "outcome",
        "duration_ms",
        "timeout_occurred",
        "retry_count",
        "attempts",
        "failure_category",
        "recovery_outcome",
        "deadline_exceeded",
        "cancellation_supported",
        "claim_count",
        "schema_valid",
    }
    assert payload["cancellation_supported"] is False
    serialized = str(payload) + caplog.text
    for forbidden in (credential_marker, str(tmp_path), VALID_JSON, "sample.png"):
        assert forbidden not in serialized


def test_reusable_wrapper_has_no_per_request_state(tmp_path: Path) -> None:
    reliable, _, records = _reliable(
        [AdapterUnavailableError("ollama", "down")],
        policy=ReliabilityPolicy(max_retries=0),
    )
    for _ in range(2):
        with pytest.raises(VIRLInferenceError):
            reliable.analyze_image(_asset(tmp_path), "Describe", {})
    assert len(records) == 2
    assert all(r.attempts == 1 and r.retry_count == 0 for r in records)
