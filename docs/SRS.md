# UVIE Software Requirements Specification (SRS)

## Version 0.1 --- Baseline requirements

## 1. Purpose

This SRS defines functional and non-functional requirements for UVIE, an
independent visual-intelligence service that exposes image, video and
visual-analysis capabilities to external AI agents and applications.

## 2. Scope

Generation 1 delivers a locally deployable service with MCP, REST and
Python interfaces; image and video ingestion; deterministic
colour/layout/geometry analysis; OCR/document extraction; VLM-backed
semantic interpretation; structured results; security controls; testing
and evaluation.

Generation 2 investigates and develops a specialised vision-language
model using curated data and pretrained components.

## 3. Definitions

-   **VLM:** Neural model trained to process visual input and language
    jointly.
-   **CV:** Classical/deep computer-vision operations.
-   **MCP:** Model Context Protocol, a standard for exposing tools and
    context to AI clients.
-   **Adapter:** Replaceable implementation behind a stable interface.
-   **Evidence:** Traceable output tied to an image region, frame,
    timestamp, OCR span or deterministic measurement.
-   **Client agent:** OpenCode or another AI application invoking UVIE.
-   **Visual session:** Optional bounded context used to refer to
    previously analysed media.

## 4. Stakeholders and user classes

  -----------------------------------------------------------------------
  Actor                               Need
  ----------------------------------- -----------------------------------
  Developer / administrator           Install, configure, update and
                                      monitor UVIE

  AI coding agent                     Invoke visual tools and consume
                                      structured results

  Application developer               Integrate through REST or Python
                                      SDK

  Researcher                          Evaluate models, datasets and
                                      fine-tuning experiments

  End user                            Ask questions about images and
                                      videos through an agent
  -----------------------------------------------------------------------

## 5. Assumptions and constraints

1.  Client agents can invoke MCP tools, HTTP endpoints or Python
    functions.
2.  A text-only LLM does not receive raw visual perception merely
    because UVIE is installed; it must invoke UVIE and use returned
    evidence.
3.  Semantic understanding requires a compatible trained VLM.
4.  Local inference performance depends on model size, quantisation,
    runtime, resolution and available memory.
5.  Initial deployment targets Windows 11.
6.  No paid API is required for the baseline.
7.  Media must be processed locally unless a separately configured
    provider is explicitly enabled.
8.  Model and dataset licences must be checked before distribution or
    commercial use.

## 6. Functional requirements

Priority: P0 = release-blocking; P1 = important; P2 = later enhancement.

### FR-001 --- Media input validation (P0)

The system shall accept configured image and video formats, validate
content signatures, reject unsupported or malformed inputs and enforce
file-size and dimension limits.

Acceptance: - Valid supported image is accepted. - Unsupported
extension/content mismatch is rejected safely. - Oversized media returns
a documented error. - Invalid media does not crash the service.

### FR-002 --- Image analysis (P0)

The system shall accept an image plus a natural-language question and
return VLM-generated visual interpretation with model metadata and
limitations.

Acceptance: - A supported image can be analysed through the application
service. - The configured VLM adapter is invoked. - The response follows
the canonical schema. - If the model is unavailable, a typed error is
returned.

### FR-003 --- Deterministic colour analysis (P0)

The system shall calculate dominant colours and configurable colour
statistics, including RGB, HEX and HSV values.

Acceptance: - Output values are derived from decoded pixels. - Palette
size and sampling method are recorded. - Alpha handling and colour-space
conversion are documented. - Unit tests cover known synthetic images.

### FR-004 --- Image metadata and geometry (P0)

The system shall report image dimensions, aspect ratio, orientation and
supported geometric measurements.

### FR-005 --- OCR/document extraction (P1)

The system shall provide OCR text and bounding regions through a
replaceable OCR adapter. It shall preserve page/region coordinates where
available.

### FR-006 --- Layout analysis (P1)

The system shall identify candidate regions, alignment, spacing and
visual hierarchy. It shall distinguish deterministic geometry from
model-inferred semantic labels.

### FR-007 --- Spatial grounding (P1)

Where the selected model or detector supports it, the system shall
return object labels and normalised or pixel-coordinate boxes/points
with coordinate conventions explicitly stated.

### FR-008 --- Image comparison (P1)

The system shall compare two or more images using selected methods such
as pixel difference, structural similarity, embedding similarity or VLM
comparison. The method must be named in the result.

### FR-009 --- Video ingestion (P1)

The system shall probe supported video files, report duration and
extract frames under configurable limits.

### FR-010 --- Video timeline analysis (P1)

The system shall preserve timestamps for sampled frames and return a
timeline of observations. It shall not claim continuous frame-by-frame
understanding when only sparse sampling was used.

### FR-011 --- Video question answering (P1)

The system shall use sampled frames and/or a video-capable VLM adapter
to answer questions about events, scene changes and temporal order.
Sampling policy and coverage limitations must be returned.

### FR-012 --- MCP tools (P0)

The system shall expose documented tools over an MCP server. Initial
tools: - `uvie_analyze_image` - `uvie_analyze_video` -
`uvie_extract_colors` - `uvie_analyze_layout` - `uvie_read_document` -
`uvie_compare_images` - `uvie_visual_question`

### FR-013 --- REST API (P1)

The system shall expose versioned HTTP endpoints with request/response
schemas equivalent to application use cases.

### FR-014 --- Python SDK (P1)

The system shall provide typed client methods that call the same service
contracts without duplicating business logic.

### FR-015 --- Model adapter registry (P0)

The system shall select a configured model adapter by capability and
profile. Application services shall not import vendor-specific SDKs
directly.

### FR-016 --- Configuration (P0)

The system shall support YAML configuration and environment overrides
for model endpoint, model ID, limits, paths, retention, logging and
concurrency.

### FR-017 --- Structured output (P0)

All public interfaces shall return versioned structured results, stable
error codes and request IDs.

### FR-018 --- Evidence and uncertainty (P0)

The system shall identify which findings are model-generated,
OCR-derived or deterministically measured. It shall represent
unknown/unsupported values as null or omitted, not fabricate them.

### FR-019 --- Session follow-up (P2)

The system may support bounded sessions that allow a client to refer to
a previously analysed asset by opaque ID. Session retention shall be
configurable and explicit.

### FR-020 --- Evaluation harness (P0)

The repository shall include repeatable test fixtures and evaluation
scripts for image understanding, OCR, colour, layout, spatial grounding
and video sampling.

### FR-021 --- Health and readiness (P1)

The service shall expose health/readiness status, including whether
configured adapters are available.

### FR-022 --- Safe cleanup (P0)

Temporary media and derived files shall be cleaned up according to
retention settings, including cleanup after failed requests.

## 7. Non-functional requirements

### NFR-001 Performance

The service shall measure and report processing latency by stage. No
fixed inference SLA is promised until baseline hardware benchmarks are
recorded.

### NFR-002 Memory

The service shall implement bounded queues, configurable concurrency,
maximum media limits and a low-memory profile.

### NFR-003 Reliability

Malformed inputs and adapter failures shall return controlled errors. A
failed model must not corrupt the service process.

### NFR-004 Portability

Core domain and application logic shall be independent of
Windows-specific paths. Windows 11 is the first supported deployment
target.

### NFR-005 Extensibility

New VLM providers, OCR engines and CV algorithms shall be added through
adapters without changing public API contracts unless a versioned
contract change is approved.

### NFR-006 Security

The service shall validate paths, prevent path traversal, restrict
allowed directories, avoid arbitrary URL fetching by default and bind
local services to loopback unless explicitly configured otherwise.

### NFR-007 Privacy

Media contents shall not be written to application logs. External
network access shall be disabled by default. Retention and deletion
behaviour shall be documented.

### NFR-008 Maintainability

The codebase shall use typed interfaces, modular packages, linting,
formatting, tests and architecture decision records.

### NFR-009 Observability

Logs shall include request IDs, task names, adapter names, timings and
error codes, but not secrets or raw media.

### NFR-010 Reproducibility

Dependency versions, model identifiers, runtime versions and evaluation
settings shall be recorded.

### NFR-011 Accessibility

Tool descriptions and error messages shall be clear, actionable and
usable by agents and developers.

### NFR-012 Licensing

A dependency/model/data licence inventory shall be maintained. No model
or dataset shall be included in a distributable build without licence
review.

## 8. Public API contracts

### 8.1 Common request fields

``` json
{
  "api_version": "v1",
  "task": "image.analyze",
  "input": {"type": "local_path", "value": "C:/allowed/input.png"},
  "question": "Describe the image.",
  "options": {"detail": "normal"}
}
```

### 8.2 Common response fields

``` json
{
  "request_id": "uuid",
  "api_version": "v1",
  "status": "completed",
  "task": "image.analyze",
  "summary": "string",
  "findings": [],
  "evidence": [],
  "measurements": {},
  "limitations": [],
  "model": {},
  "timing_ms": {}
}
```

### 8.3 Error response

``` json
{
  "request_id": "uuid",
  "status": "error",
  "error": {
    "code": "MEDIA_UNSUPPORTED",
    "message": "The supplied media format is not supported.",
    "retryable": false
  }
}
```

### 8.4 Coordinate conventions

-   Pixel boxes use `[x_min, y_min, x_max, y_max]` with origin at
    top-left.
-   Normalised boxes use values in `[0,1]` relative to original image
    width and height.
-   The response must declare coordinate space and source dimensions.
-   Cropped/tilled image coordinates must be mapped back to
    original-image coordinates before public output, or explicitly
    labelled crop-relative.

## 9. Security and threat requirements

-   Do not trust file extensions or MIME headers alone.
-   Restrict local-path access to configured roots.
-   Reject traversal, device paths and unexpected symlinks where
    applicable.
-   Do not fetch arbitrary remote URLs by default; protect against SSRF
    if URL support is later enabled.
-   Limit decoded pixel count to reduce decompression-bomb risk.
-   Invoke FFmpeg with argument arrays, not shell-concatenated user
    input.
-   Run decoders with timeouts and bounded resources.
-   Never execute code, macros or instructions found inside analysed
    media.
-   Treat image/video content as untrusted data, not agent instructions.
-   Keep model prompt templates versioned and resistant to prompt
    injection embedded in documents/screenshots.
-   Bind local REST service to `127.0.0.1` by default.
-   If network exposure is enabled, require authentication and explicit
    CORS policy.

## 10. Acceptance and release gates

A release candidate must: 1. Pass all unit tests. 2. Pass MCP and REST
contract tests. 3. Pass media security tests. 4. Run a baseline
benchmark on the target PC. 5. Produce a model/runtime/licence manifest.
6. Document known limitations and unsupported formats. 7. Demonstrate
OpenCode tool discovery and invocation with Big Pickle. 8. Preserve the
text-only client model and avoid hidden provider calls.
