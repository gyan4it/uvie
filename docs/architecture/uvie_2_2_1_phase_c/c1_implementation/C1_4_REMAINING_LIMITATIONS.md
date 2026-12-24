# C1.4 — Remaining Limitations

Status: **PASS WITH LIMITATIONS**. Each limitation below is real, measured or read from the code,
and none is silently worked around. Items 1–4 are the substantive ones.

## 1. The unified v2.0 perception payload carries no provenance

`reason_perception()` (MCP `uvie_perceive`, the `perception` key of `uvie_analyze_image`, and REST
`/v1/perceive`) has the same shape as after C1.3: no `provenance`, no `evidence_envelope`, no
claim-level parent ids.

- **Why:** four existing tests require cross-run payload equality after normalising only UUIDs and
  `timing_ms`-style keys. Real capture timestamps/durations and the envelope's mandatory `timestamp`
  cannot satisfy that, and the MCP legacy fallback builds its own `OpenCVLayoutAnalyzer`, so it
  cannot reproduce the orchestrator's service provenance without drift.
- **Mitigation:** provenance is captured on the domain `AnalysisResult` (including the tiled legacy
  result), on all five service results, and in the `reason()` payload with its envelope.
- **Follow-up candidate (needs a C1.1 contract decision, not C1.4):** version the perception schema
  (e.g. 2.1) with an explicit provenance member and update the parity comparison to ignore volatile
  fields, instead of changing the payload silently.

## 2. Legacy v1 result schemas do not serialise provenance

`_result_to_dict()` (shared by MCP and REST) is unchanged, so MCP `uvie_analyze_image`,
`uvie_analyze_layout`, `uvie_visual_question` and REST `/v1/analyze/image` expose no `provenance`
key. REST `/v1/analyze/layout`, `/v1/analyze/document`, `/v1/analyze/colors`,
`/v1/analyze/video`, `/v1/analyze/visual_question` and the MCP document/colour/video tools do expose
it because they already return service dictionaries. This asymmetry is deliberate: the strict
key-set test in `test_c1_2_rest_orchestrator_wiring.py` and the frozen MCP v1 schema take precedence.

## 3. Some fields stay `None` or defaulted, by honest non-availability

| Field | Limitation |
|-------|------------|
| `model_digest` | Populated only when the adapter identity was already fetched for the VLM cache (cache enabled). C1.4 adds **no** extra `/api/tags` call just for provenance; otherwise `None`. |
| `source_hash` | Document/layout/colour/video hash at most 64 MiB (`SOURCE_HASH_MAX_BYTES`); larger inputs (typical videos) yield `None` rather than a long CPU-only hash. The image service keeps its pre-existing uncapped chunked digest because the cache already required it. |
| `coordinate_space` | VLM and colour results have no measured coordinates, so the Phase B default `pixel` is reported as a default, not as a measurement. |
| `model_id` / `adapter` for deterministic analyzers | `model_id`/`model_digest` are `None` (no model). `engine`/`adapter` use the real runtime class name (e.g. `OpenCVLayoutAnalyzer`) when the analyzer does not self-report an engine. |
| `duration_ms` (VLM) | Comes from C1.3 diagnostics when the reliable adapter is wired; otherwise from wall-clock measurement around the single adapter call. Cached results report cache-retrieval time, not inference time, and say so via `transformation_history=["observation_loaded_from_vlm_cache"]`. |

## 4. Lineage is per-call, not persistent, and has two documented roots

- There is no provenance database, event log or cross-request chain (explicitly out of scope).
- Service-level source evidence (per capability) and the orchestrator run-level source evidence are
  distinct real records; a compound answer therefore contains several source-evidence records for
  the same asset (at most five small records). This is intentional and documented in the lineage
  report, but a consumer expecting exactly one root must read the semantics first.
- A whole-image VLM observation has **no** parent unless the caller supplies one (e.g. MCP per-frame
  analysis passes the frame's evidence id). No parent is invented to make the graph look complete.
- MCP per-frame VLM parent linkage is only active with a real `ImageAnalysisService`; test doubles
  or custom implementations keep the old call shape and produce no parent ids.

## 5. Repeated bounded hashing across capabilities

Each service computes the asset hash independently, so a compound run may stream the same file up to
four times (image, OCR, layout, colour). Memory stays bounded (1 MiB chunks) and there is no shared
mutable cache, but no cross-capability hash memoisation was added in C1.4. If profiling shows this
matters on large images, a request-scoped digest passed through the orchestrator is the clean fix.

## 6. Reliability diagnostics remain separate from domain provenance

Retry counts, attempts, failure categories, recovery outcome, deadline/cancellation flags, claim
counts and schema validity are **not** provenance fields and are not serialised into responses. They
remain available through the `uvie.virl_inference` log records and `VIRLInferenceError.diagnostics`.
C1.3's documented limitation also stands: an in-flight synchronous `httpx.Client.post` cannot be
interrupted (`cancellation_supported=False`); C1.4 changes nothing about that.

## 7. Explicitly out of scope (unchanged by C1.4)

- PDF handler extraction/redesign and PDF-specific provenance (C1.5). Per-page pipelines inherit the
  service-level provenance internally, but PDF response shapes are untouched.
- Typed fusion output migration; spatial/semantic/temporal conflict detection; JobQueue reliability;
  temp-file crash recovery; database schema or provenance persistence; MCP/REST redesign; C1.6.
- `EvidenceEnvelope` is created for cross-subsystem exchange (`reason()` output and
  `envelope_for_provenance()`); it is **not** the canonical application transport.

## 8. Environment / test caveats

- Validation ran with the project venv on Windows 11, CPU-only, 8 GB RAM, no Ollama/Tesseract/video
  decoding in the new tests. Production VLM provenance with a live Ollama model is exercised only
  through the C1.3 fake-transport integration tests plus the new single-call diagnostics test, not
  through a real model run in this phase.
- No memory-pressure failure occurred during C1.4 (free RAM 1833 MB before, 1784 MB after). The
  C1.3-era host-pressure PDF failure class did not recur; if it reappears under load, record the
  exact command, free RAM and failing tests rather than weakening the memory safety gates.
