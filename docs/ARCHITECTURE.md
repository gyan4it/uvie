# UVIE --- Universal Vision Intelligence Engine

## Development Package v0.1 --- Architecture Baseline

**Status:** Proposed baseline; requires repository audit and approval
before implementation\
**Target:** Windows 11, local-first, 16 GB RAM development workstation\
**Primary client:** OpenCode with Big Pickle\
**Interfaces:** MCP, REST API, Python SDK\
**Model strategy:** Pretrained VLM adapters first; custom
vision-language research track later

------------------------------------------------------------------------

## 1. Executive definition

UVIE is a standalone, model-agnostic visual-intelligence service that
exposes visual capabilities to external AI agents. It accepts image,
video and related visual inputs, runs suitable specialist processing
and/or a vision-language model (VLM), and returns structured,
evidence-linked results.

UVIE does **not** modify the weights or internal architecture of a
text-only client LLM. It gives that LLM access to visual analysis as an
external tool. The client remains responsible for its broader
conversation, coding and task reasoning.

The software is model-agnostic at its **integration boundary**, not
magically model-independent internally. Semantic visual understanding
requires a trained visual model. UVIE encapsulates that model behind
replaceable adapters.

## 2. Product goals

1.  Provide image and video understanding to compatible text-only
    agents.
2.  Provide deterministic visual measurements for colour, geometry,
    dimensions, layout and motion.
3.  Expose consistent tools through MCP, HTTP and Python.
4.  Keep model providers, inference runtimes and client agents
    replaceable.
5.  Operate locally without paid API dependencies.
6.  Establish a controlled path toward a specialised UVIE
    vision-language model.
7.  Produce evidence-rich, machine-readable results instead of
    ungrounded prose alone.

## 3. Non-goals for Generation 1

-   Training a foundation VLM from random initialisation.
-   Guaranteeing perfect perception or reasoning.
-   Replacing the client LLM.
-   Treating OCR, OpenCV, object detection or image embeddings alone as
    full semantic vision.
-   Performing unrestricted desktop control or executing actions based
    solely on visual interpretation.
-   Uploading user media to external services by default.
-   Claiming exact physical measurements from a single image without
    calibration.

## 4. System context

``` mermaid
flowchart TD
    U[User / Developer] --> A[OpenCode + Big Pickle]
    A -->|MCP tool call| M[MCP Adapter]
    A -->|HTTP request| R[REST Adapter]
    A -->|Python call| S[Python SDK]
    M --> G[UVIE Application Service]
    R --> G
    S --> G
    G --> P[Input Validation & Media Pipeline]
    P --> O[Task Orchestrator]
    O --> C[Classical CV Services]
    O --> V[VLM Adapter Layer]
    O --> D[Document / OCR Services]
    O --> T[Video Timeline Service]
    C --> N[Evidence & Result Normaliser]
    V --> N
    D --> N
    T --> N
    N --> G
    G --> A
    A -->|uses evidence in its own reasoning| U
```

## 5. Architectural layers

### 5.1 Integration layer

-   MCP server for agent tool discovery and invocation.
-   REST API for language-agnostic clients.
-   Python SDK as a typed convenience wrapper.
-   Authentication, request IDs, rate limits and API versioning.

### 5.2 Application layer

-   Use-case services: analyse image, analyse video, compare images,
    inspect layout, extract palette, inspect document, ask visual
    question.
-   Task routing and capability selection.
-   Session/context references for follow-up questions.
-   Result normalisation and error mapping.

### 5.3 Media layer

-   File validation by content signature, not extension alone.
-   Safe decoding, metadata extraction, image orientation correction.
-   Image resizing/tiling policy with original dimensions retained.
-   Video probing, frame sampling, timestamp preservation and bounded
    extraction.
-   Temporary-file lifecycle and configurable retention.

### 5.4 Intelligence layer

-   Deterministic CV: colour, dimensions, edges, contours, geometry,
    image similarity and selected motion measurements.
-   OCR/document extraction adapters.
-   Optional specialist detectors/segmenters.
-   VLM adapters for semantic visual question answering, descriptions,
    diagrams, chart interpretation and grounded explanations.
-   Confidence and evidence metadata; confidence must not be fabricated
    if the model does not provide calibrated scores.

### 5.5 Model runtime layer

Define a provider-neutral `VisionModelAdapter` interface. Initial
adapters may target Ollama and a local Transformers runtime. A future
adapter can target another local runtime or an explicitly enabled remote
provider. No business logic should import a specific model SDK directly.

### 5.6 Research layer (Generation 2)

-   Dataset registry and provenance.
-   Data cleaning, deduplication and licensing review.
-   Vision encoder experiments.
-   Projector/alignment experiments.
-   Multimodal instruction tuning.
-   Evaluation harness and model cards.
-   Fine-tuning only after baseline evaluation proves a measurable gap.

## 6. Model strategy

### Generation 1: pretrained model integration

Use one compact VLM as the first supported semantic engine, selected by
benchmark and actual workstation memory tests. Candidate models include
Qwen2.5-VL 3B or another actively maintained, compatible open-weight
VLM. Verify current model availability, runtime support, licence, memory
use and Windows compatibility before pinning a release.

Use Ollama as an optional inference backend, not as a required
architectural dependency. A Transformers adapter may be added where
runtime support or output fidelity requires it.

### Generation 2: specialised model

Progress through: 1. Task-specific dataset and evaluation benchmark. 2.
Vision encoder selection or adaptation. 3. Language-backbone
compatibility decision. 4. Projector / multimodal alignment experiments.
5. Multimodal instruction tuning. 6. Quantisation and deployment
evaluation.

A custom VLM is a model with learned visual-language alignment, not a
set of OpenCV functions and not merely a skill prompt.

## 7. Model-agnostic contract

The client agent must only need to know: - Tool name and JSON input
schema. - Output schema and error codes. - How to provide a local file
or approved media reference. - How to retrieve a result or follow-up
context.

The client must not need to know: - Which VLM is installed. - Whether
inference uses Ollama or Transformers. - Which OCR or CV library is
used. - How frames or image crops are generated.

### Canonical request

``` json
{
  "api_version": "v1",
  "task": "image.analyze",
  "input": {
    "source": {"type": "local_path", "value": "C:/work/screen.png"}
  },
  "question": "Explain the visible interface and identify alignment problems.",
  "options": {
    "detail": "high",
    "include_ocr": true,
    "include_layout": true,
    "include_colors": true
  }
}
```

### Canonical response

``` json
{
  "request_id": "generated-uuid",
  "status": "completed",
  "task": "image.analyze",
  "summary": "A dashboard with a left navigation panel and a main content area.",
  "findings": [],
  "evidence": [],
  "measurements": {},
  "limitations": [],
  "model": {"adapter": "ollama", "model_id": "configured-model"},
  "timing_ms": {"total": 0}
}
```

The sample values are illustrative. Runtime must generate actual
identifiers and measurements.

## 8. OpenCode + Big Pickle integration

OpenCode connects to UVIE as an MCP client. UVIE is an MCP server
exposing tools. Big Pickle remains the agent's selected model; UVIE does
not replace it.

Integration requirements: - Confirm the installed OpenCode version's MCP
configuration format from its current official documentation. -
Configure UVIE as a local stdio MCP server initially; optionally add
HTTP transport if supported by the chosen MCP SDK and OpenCode
version. - Keep tool descriptions concise, explicit and task-oriented. -
Do not assume Big Pickle supports native image input. The agent calls
UVIE tools and receives text/JSON evidence. - Test tool discovery, tool
invocation, large-result handling, path permissions and error
propagation using the actual OpenCode + Big Pickle configuration. - If
the model fails to call tools reliably, use explicit agent instructions
and a deterministic workflow; do not claim the model has gained native
visual perception.

## 9. Recommended repository layout

``` text
uvie/
├── AGENTS.md
├── README.md
├── pyproject.toml
├── .gitignore
├── .env.example
├── config/
│   ├── default.yaml
│   └── model_profiles.yaml
├── docs/
│   ├── ARCHITECTURE.md
│   ├── SRS.md
│   ├── COMPONENT_SPECIFICATIONS.md
│   ├── MASTER_DEVELOPMENT_CONTROLLER.md
│   ├── PROMPT_LIBRARY.md
│   ├── GIT_GOVERNANCE.md
│   └── ROADMAP.md
├── src/uvie/
│   ├── api/
│   ├── application/
│   ├── domain/
│   ├── media/
│   ├── intelligence/
│   │   ├── cv/
│   │   ├── ocr/
│   │   ├── video/
│   │   └── vlm/
│   ├── adapters/
│   │   ├── mcp/
│   │   ├── rest/
│   │   └── models/
│   ├── security/
│   ├── storage/
│   └── observability/
├── sdk/python/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── contract/
│   ├── evaluation/
│   └── fixtures/
├── benchmarks/
├── datasets/
│   └── README.md
├── scripts/
└── research/
    ├── experiments/
    └── model_cards/
```

## 10. Technology baseline

  -----------------------------------------------------------------------
  Area                    Initial choice          Rule
  ----------------------- ----------------------- -----------------------
  Language                Python 3.11 or 3.12     Pin and test exact
                                                  version

  Packaging               `pyproject.toml`        Reproducible
                                                  dependencies

  API                     FastAPI + Pydantic      Versioned schemas

  MCP                     Official Python MCP SDK Pin version; contract
                                                  tests

  CV                      OpenCV + Pillow + NumPy Deterministic tasks

  Video                   FFmpeg/ffprobe          Optional system
                                                  dependency; document
                                                  install

  VLM runtime             Ollama adapter first    Pluggable, not
                                                  hard-coded

  Alternative runtime     Transformers adapter    Add after baseline

  Tests                   pytest                  Unit, integration,
                                                  contract, evaluation

  Quality                 Ruff + mypy             CI-enforced

  Logging                 Python structured       No media contents in
                          logging                 logs

  Config                  YAML + environment      Secrets never committed
                          overrides               
  -----------------------------------------------------------------------

## 11. Performance and workstation constraints

The 16 GB workstation is a development target, not a promise that every
VLM will run comfortably. Establish a benchmark before selecting the
default model: - idle memory; - peak resident memory during image
inference; - cold-start and warm inference latency; - image resolution
and number of crops; - CPU utilisation; - concurrent request behaviour.

Default to one VLM inference at a time, bounded image sizes, bounded
video frame sampling and configurable queues. Avoid loading multiple
large models simultaneously. Support a low-memory profile.

## 12. Core quality principles

-   Evidence before interpretation.
-   Deterministic measurements where possible.
-   Explicit uncertainty and limitations.
-   No invented coordinates, colours, timestamps or confidence.
-   Model adapter isolation.
-   Versioned contracts.
-   Reproducible tests.
-   Secure media handling.
-   User-controlled retention.
-   No silent external network calls.
