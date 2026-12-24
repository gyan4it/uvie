# C1.3 — Reliability Policy

**Document:** UVIE 2.2.1 Phase C1.3 — VLM Inference Reliability Policy  
**Date:** 2026-12-24  
**Repository:** `C:\UVIE\uvie`  
**Implementation:** `src/uvie/application/inference_reliability.py`  
**Configuration source:** `config.models.ollama.retries`, `config.models.ollama.timeout_seconds`

---

## 1. Scope

One policy applies to the single shared `ReliableVisionAdapter` around the one
existing `OllamaAdapter`. It governs `analyze_image()` only. `analyze_video()`,
`capabilities()`, `cache_identity()`, `health_check()`, and `close()` are pure
delegations with no retry or deadline wrapper. No transport-specific branch
exists in the policy: REST and MCP execute the identical implementation.

---

## 2. Policy parameters and hard bounds

`ReliabilityPolicy` is a frozen dataclass; the entire retry budget is a
strictly finite loop `while attempts <= max_retries` (at most `max_retries + 1`
provider calls).

| Parameter | Default | Clamp / hard bound | Config source |
|---|---|---|---|
| `max_retries` | `1` | `0..3` (`_MAX_ALLOWED_RETRIES = 3`) | `models.ollama.retries` |
| `backoff_base_seconds` | `0.2` | `>= 0.0` | internal default |
| `backoff_max_seconds` | `1.0` | `0..5.0` | internal default |
| `inference_timeout_seconds` | `180.0` | `>= 0.001` | `models.ollama.timeout_seconds` |
| `overall_deadline_seconds` | `180.0` | `>= 0.001` | `models.ollama.timeout_seconds` |
| `cancellation_check` | `None` | callable returning `bool`, optional | injected by caller |

Backoff for retry `n` (1-based) is
`min(backoff_base_seconds * 2**(n-1), backoff_max_seconds)` — bounded
exponential, never unbounded.

---

## 3. Classification before retry

Retries are allowed only when **both** the classified error code and the VIRL
outcome are in the conservative allowlist:

```
RETRYABLE_OUTCOMES  = {FAILED_TRANSPORT, FAILED_TIMEOUT, FAILED_EMPTY_RESPONSE}
RETRYABLE_ERROR_CODES = {ADAPTER_UNAVAILABLE, MODEL_TIMEOUT,
                         MODEL_UNAVAILABLE, RATE_LIMITED}
```

Typical retryable failures: `httpx.TimeoutException` → `MODEL_TIMEOUT` /
`FAILED_TIMEOUT`; `httpx.RequestError` → `ADAPTER_UNAVAILABLE` /
`FAILED_TRANSPORT`; HTTP 408 → `MODEL_TIMEOUT`; HTTP 429 → `RATE_LIMITED`;
HTTP 5xx → `MODEL_UNAVAILABLE`; empty model response →
`FAILED_EMPTY_RESPONSE`.

Never retried: `OUTPUT_SCHEMA_INVALID` / malformed structured JSON,
`MEDIA_INVALID`, `MEDIA_UNSUPPORTED`, `PATH_NOT_ALLOWED`, `FILE_NOT_FOUND`,
`INVALID_ARGUMENT`, `MODEL_NOT_CONFIGURED`, `TASK_UNSUPPORTED`,
`MODEL_OUT_OF_MEMORY`, `RESOURCE_LIMIT`, `INTERNAL_ERROR`, `CANCELLED`,
HTTP 4xx other than 408/429 (permanent client-side rejection mapped to
`FAILED_MODEL`), and any unknown/unclassified exception. Unrecognised codes
are never added to the retry allowlist.

The original failure taxonomy code is preserved through retries and exhaustion;
`VIRLInferenceError` emits the curated registry message and `retryable` flag so
REST (HTTP status) and MCP (`error.retryable`) mapping remain consistent.

---

## 4. Deadline semantics

- `deadline = time.monotonic() + overall_deadline_seconds` is fixed at the
  start of `analyze_image()`; retries never reset it.
- Checked **before each attempt**, **before sleeping for backoff** (if
  `now + backoff >= deadline`, stop without retrying), and **after each
  failure** (`deadline_hit = time.monotonic() >= deadline`).
- On deadline stop, the original `code`, `outcome`, `retry_count`, and
  `attempts` are preserved and `recovery_outcome="deadline_exceeded"`,
  `deadline_exceeded=True`, `timeout_occurred=True`.
- No synchronous sleep or retry can extend past the overall deadline except
  the unavoidable duration of the last in-flight provider call.

---

## 5. Timeout and cancellation honesty

`OllamaAdapter` uses a synchronous `httpx.Client` with a configured timeout;
the deadline in this policy prevents further attempts/backoff but **cannot
interrupt an in-flight `httpx.Client.post`**. Therefore:

- `cancellation_supported=False` is reported in every `InferenceDiagnostics`
  record.
- Caller-side cancellation via `policy.cancellation_check` is checked before
  every attempt and emits `CANCELLED` diagnostics with
  `recovery_outcome="cancelled"` before raising `asyncio.CancelledError`.
- `asyncio.CancelledError`, `KeyboardInterrupt`, and `SystemExit` raised by the
  adapter are logged as `CANCELLED` and re-raised immediately, never retried.
- Cleanup is predictable: no threads, tasks, sockets, or background workers
  are owned by the wrapper; the single existing `OllamaAdapter` owns its
  `httpx.Client` lifecycle.

---

## 6. Diagnostics contract

One bounded `InferenceDiagnostics` record per scheduled retry, terminal
failure, cancellation, or success:

| Field | Meaning |
|---|---|
| `model_id` | From VIRL layer (config model id) |
| `outcome` | VIRL `InferenceOutcome.value` |
| `duration_ms` | Rounded total call duration |
| `timeout_occurred` | Timeout seen on any attempt or deadline hit |
| `retry_count` | Retries performed so far |
| `attempts` | Provider calls made so far |
| `failure_category` | Preserved taxonomy code or `"NONE"` |
| `recovery_outcome` | `first_attempt_success`, `retry_scheduled`, `recovered_after_retry`, `exhausted_retries`, `timeout`, `permanent_failure`, `deadline_exceeded`, `cancelled` |
| `deadline_exceeded` | Overall deadline stopped the call |
| `cancellation_supported` | Always `False` (honest capability flag) |
| `claim_count` | Number of VIRL-extracted claims (diagnostic only) |
| `schema_valid` | VIRL structured validation result |

Emission is `logger.info("uvie.virl_inference %s", ...)` plus an optional
`on_diagnostics` callback wrapped in `try/except` so observability can never
break inference. No credentials, raw exception text, model output, payloads,
or paths are included.

---

*Document: C1_3_RELIABILITY_POLICY.md*
