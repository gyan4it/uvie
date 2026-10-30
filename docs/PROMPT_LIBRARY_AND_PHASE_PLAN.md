# UVIE Prompt Library and Phased Implementation Plan

## Version 0.1

## 1. Prompt execution map

  -----------------------------------------------------------------------
  Prompt ID         Phase             Deliverable       Gate
  ----------------- ----------------- ----------------- -----------------
  UVIE-MP-00        Governance        Master controller Approve baseline
                                      and repository    
                                      audit             

  UVIE-SP-01        P00               Repository        Clean baseline
                                      bootstrap, Git,   
                                      docs and CI       
                                      skeleton          

  UVIE-SP-02        P01               Requirements      SRS approved
                                      traceability and  
                                      ADRs              

  UVIE-SP-03        P02               Domain models,    Contract tests
                                      schemas, ports    pass
                                      and config        

  UVIE-SP-04        P03               Media validation  Security/media
                                      and image         tests pass
                                      pipeline          

  UVIE-SP-05        P04               VLM adapter and   Real image
                                      image Q&A         inference passes

  UVIE-SP-06        P05               Colour, metadata  Deterministic
                                      and geometry      fixtures pass

  UVIE-SP-07        P06               OCR and document  OCR benchmark
                                      extraction        baseline

  UVIE-SP-08        P07               Layout and        Coordinate tests
                                      spatial analysis  pass

  UVIE-SP-09        P08               Video probe,      Timestamp tests
                                      sampling and      pass
                                      timeline          

  UVIE-SP-10        P09               Visual reasoning  Grounding
                                      orchestration and evaluation
                                      evidence          

  UVIE-SP-11        P10               MCP server        MCP contract
                                                        passes

  UVIE-SP-12        P11               REST API and      API contract
                                      Python SDK        passes

  UVIE-SP-13        P12               OpenCode + Big    Real agent test
                                      Pickle            passes
                                      integration       

  UVIE-SP-14        P13               Evaluation,       Release
                                      performance and   thresholds
                                      regression        approved

  UVIE-SP-15        P14               Security,         Release checklist
                                      packaging and     passes
                                      release           

  UVIE-RP-01        Research          Custom VLM        Research proposal
                                      feasibility and   approved
                                      dataset plan      

  UVIE-RP-02        Research          Vision encoder    Baseline
                                      and alignment     comparison
                                      experiments       

  UVIE-RP-03        Research          Fine-tuning and   Data/licence
                                      evaluation        approval
                                      pipeline          

  UVIE-RP-04        Research          UVIE specialised  Model card and
                                      VLM prototype     evaluation
  -----------------------------------------------------------------------

## 2. Standard sub-prompt header

Every sub-prompt must include: - Prompt ID and phase. - Objective. -
Required documents. - Prerequisites. - Scope and explicit exclusions. -
Files/components likely affected. - Acceptance criteria. - Required
tests. - Security/licence considerations. - Required report. - Stop
condition.

## 3. Sub-prompts

### UVIE-SP-01 --- Repository Bootstrap and Governance

Inspect the repository and Git state. Create or reconcile the approved
directory structure, `pyproject.toml`, `.gitignore`, `README.md`,
`AGENTS.md`, changelog, ADR index, test skeleton and CI workflow. Do not
overwrite existing files without reviewing them. Establish branch
strategy and baseline commit. Verify clean working tree and minimal CI
checks.

Acceptance: reproducible environment setup documented; no secrets or
model weights tracked; lint/test workflow runs.

### UVIE-SP-02 --- Requirements and Architecture Traceability

Convert every SRS requirement into a traceability matrix mapping
requirement → component → API/tool → test → phase. Identify
contradictions, risks and unresolved choices. Create ADRs for Python
version, MCP SDK, inference backend, OCR engine, storage and video
policy. Do not silently select a large model.

Acceptance: every P0 requirement has an owner component and test plan;
open decisions are listed.

### UVIE-SP-03 --- Domain, Contracts and Configuration

Implement domain dataclasses/Pydantic boundary schemas, enums, stable
error taxonomy, adapter ports, configuration loader and schema
versioning. Keep domain independent from infrastructure. Add schema
validation and contract tests.

Acceptance: canonical request, result and error schemas validate;
adapters can be faked in tests.

### UVIE-SP-04 --- Secure Media Pipeline

Implement image/video file validation, content sniffing, allowed-root
path resolution, pixel/file limits, safe temporary storage, EXIF
orientation, metadata and cleanup. Add malformed-file and path traversal
tests. Do not enable remote URL ingestion.

Acceptance: invalid files fail safely; no path escape; temp files are
cleaned after success and failure.

### UVIE-SP-05 --- Pretrained VLM Adapter

Implement the first configured VLM adapter behind `VisionModelAdapter`.
Begin with a compact candidate model only after checking current runtime
support, licence and actual PC memory. Add health check, timeouts,
single-request queue, prompt versioning, image Q&A and structured
response normalisation. Add fake-adapter tests and a separately marked
real-model integration test.

Acceptance: a real local image can be submitted and answered; model
metadata and limitations are returned; core application tests pass
without a downloaded model.

### UVIE-SP-06 --- Deterministic Image Intelligence

Implement colour palette extraction, RGB/HEX/HSV conversion, aspect
ratio, dimensions and selected geometric measurements. Define sampling
and alpha policy. Do not ask a VLM to calculate pixel-exact colour
values.

Acceptance: synthetic image fixtures produce expected values within
documented tolerances.

### UVIE-SP-07 --- OCR and Document Intelligence

Add a replaceable OCR adapter. Extract text spans, reading order and
bounding regions where supported. Add document-page handling and
language configuration. Preserve raw OCR and avoid silently correcting
text. Evaluate on a small, licensed, representative local test set.

Acceptance: OCR output has provenance, region coordinates and documented
limitations.

### UVIE-SP-08 --- Layout, Pattern and Spatial Intelligence

Implement layout candidate regions, alignment/spacing cues, repeated
pattern analysis and coordinate normalisation. Combine CV/OCR/VLM
outputs without conflating their provenance. Add screenshot fixtures and
coordinate-transform tests.

Acceptance: all boxes map correctly to original-image coordinates;
inferred labels are marked as inferred.

### UVIE-SP-09 --- Video Intelligence

Implement ffprobe validation, bounded frame extraction, timestamps,
sampling strategies and timeline aggregation. Add configurable maximum
duration, frames, resolution and extraction timeout. Distinguish
sampled-frame findings from continuous video model findings.

Acceptance: known test clip yields expected timestamps; sampling
limitations appear in response; cleanup is verified.

### UVIE-SP-10 --- Visual Reasoning and Evidence

Implement orchestration for compound tasks: question → select
capabilities → execute CV/OCR/VLM → aggregate evidence → produce
structured answer. Prevent prompt injection from media content. Require
evidence references for claims when available. Add evaluation cases for
contradictions and uncertainty.

Acceptance: output separates measured facts, extracted text and model
interpretation; unknowns remain unknown.

### UVIE-SP-11 --- MCP Server

Expose the approved tools using the official MCP Python SDK. Start with
local stdio transport for OpenCode. Ensure tool schemas are concise and
typed. Map application errors to safe tool results. Add tool discovery
and invocation tests.

Acceptance: MCP client discovers and invokes tools; no vendor model
dependency leaks into tool schema.

### UVIE-SP-12 --- REST API and Python SDK

Implement versioned FastAPI routes, request validation,
health/capabilities endpoints and a thin Python SDK. Keep business logic
in application services. Add authentication only if network exposure is
enabled; loopback is default.

Acceptance: REST and SDK results conform to the same canonical schemas
as MCP.

### UVIE-SP-13 --- OpenCode + Big Pickle Integration

Check the installed OpenCode version and current official MCP
configuration documentation. Configure UVIE as a local MCP server.
Confirm Big Pickle can discover and invoke tools through the actual
agent environment. Add a repository-level agent instruction explaining
when to call UVIE, how to pass allowed media paths and how to use
evidence. Do not assume native vision support or model-specific
tool-call behaviour without testing.

Acceptance: from OpenCode, ask a question about a local screenshot;
agent calls UVIE; UVIE returns visual evidence; Big Pickle uses it to
produce a useful answer. Record exact versions and configuration with
secrets removed.

### UVIE-SP-14 --- Evaluation and Performance

Create a versioned evaluation set with licence/provenance records.
Measure task success, OCR quality, coordinate accuracy, colour error,
video timestamp error, latency and peak RAM. Separate deterministic
metric tests from human-rated semantic evaluation. Establish thresholds
from baseline data rather than inventing targets.

Acceptance: benchmark report is repeatable and includes hardware, model,
quantisation, runtime, resolution and settings.

### UVIE-SP-15 --- Security and Release

Review path security, file parsing, prompt injection, temporary files,
logging, dependency vulnerabilities, local network binding,
configuration and packaging. Create installer/setup guide,
troubleshooting guide, model manifest, licence inventory and release
notes.

Acceptance: release checklist signed off; known limitations documented;
clean installation tested.

## 4. Generation 2 research prompts

### UVIE-RP-01 --- Custom VLM Feasibility

Identify target tasks where Generation 1 underperforms. Build a
benchmark and data plan. Compare candidate vision encoders and language
backbones, licences, compute requirements and compatibility. Recommend
whether to adapt an existing VLM or train alignment components. No
training until data and compute plan is approved.

### UVIE-RP-02 --- Encoder and Alignment Experiments

Set up reproducible experiments using a pretrained vision encoder and
compatible language backbone. Investigate feature dimensions, projector
design, token strategy, image resolution, freezing/unfreezing schedules
and alignment loss. Use small controlled experiments and record seeds,
versions and metrics.

### UVIE-RP-03 --- Dataset and Fine-tuning Pipeline

Implement data manifests, source/licence/provenance fields,
deduplication, quality filters, train/validation/test splits, image-text
pair validation and contamination checks. Build training configuration
and checkpoint management. Never scrape or redistribute unlicensed data.

### UVIE-RP-04 --- Specialised UVIE VLM Prototype

Train or fine-tune only the approved components on the approved dataset.
Evaluate against the Generation 1 baseline. Publish a model card with
intended use, limitations, dataset provenance, compute, licence and
benchmark results. Keep the model behind the same UVIE adapter
interface.

## 5. Phase gates and release strategy

### MVP Gate

Required: P00--P05, P10 minimum MCP interface, image Q&A, secure image
pipeline, colour/metadata, tests and OpenCode proof of concept.

### Beta Gate

Required: OCR, layout/spatial, video sampling, REST/SDK, evaluation and
documented performance.

### 1.0 Gate

Required: security review, packaging, installation guide, stable
schemas, release manifest, regression suite and actual OpenCode + Big
Pickle acceptance test.

### Research Gate

Generation 2 begins only after 1.0 baseline and benchmark report are
approved.

## 6. Initial milestone sequence

1.  Audit current machine, repository and OpenCode configuration.
2.  Approve architecture and SRS.
3.  Bootstrap Git and project skeleton.
4.  Establish canonical schemas and fake adapters.
5.  Validate one real compact VLM on a small set of images.
6.  Build the secure media pipeline.
7.  Add deterministic colour analysis.
8.  Add MCP and connect OpenCode.
9.  Expand OCR/layout/video.
10. Benchmark and harden.
11. Research custom VLM architecture.

The order may be adjusted only through an ADR and updated dependency
map.
