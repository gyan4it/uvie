# C1.4 — Evidence Lineage Report

Scope: how real parent/child evidence lineage is created, preserved and serialised in UVIE 2.2.1
after C1.4. Authoritative types are Phase B `Evidence` (UUID identity + `str_id`) and `Provenance`
(`parent_evidence_ids`). No graph database, no persistence layer, no new model.

## 1. Lineage model

```
MediaAsset (submitted input)
   │  source_evidence(asset, method=...)            ← real UUID Evidence, kind="media_source"
   ▼
Evidence S  (kind="media_source" | "video_source", asset_ref=asset.asset_id)
   │  parent_evidence_ids = [S.str_id]
   ▼
Service result provenance  (how the measurement/observation was produced)
   │
   ├─ video: Evidence F_i (kind="video_frame", timestamp_ms=<real frame time>, parents=[S])
   │            └─ MCP per-frame VLM observation: parents=[F_i]
   ▼
Orchestrator run source Evidence R (method="visual_reasoning_input" / "perception_pipeline_input")
   │  components: each capability's own provenance (with its own parents)
   ▼
Pipeline Provenance + EvidenceEnvelope
   parent_evidence_ids = [R] + all component parent ids (deduplicated)
```

Two distinct roots exist by design and are documented, not conflated:

- **Service-level source evidence** (`S`) — created by document/layout/colour/video when the caller
  did not supply parents. It represents the exact asset that service consumed.
- **Run-level source evidence** (`R`) — created by `DefaultVisualReasoningOrchestrator.reason()` for
  the compound answer. Component provenance keeps its own `S` identities; the pipeline record points
  at `R` **and** at every component parent, so multi-parent derivation is explicit.

## 2. Rules (enforced by `provenance_capture.py`)

| Rule | Implementation | Test |
|------|----------------|------|
| Never invent a parent | Parents come from the caller or from a real `Evidence` created and emitted in the same payload. | `test_services_accept_real_multi_parent_lineage`, `test_image_service_populates_real_provenance` (empty parents) |
| Resolvability | Every referenced parent id appears in `source_evidence`, `evidence[]` or `evidence_records` of the same response. | `test_reason_aggregates_component_provenance_and_envelope` |
| UUID identity + `str_id` preserved | `Evidence`/`Finding` are frozen dataclasses; updates use `dataclasses.replace`, never new ids. | `test_propagate_parent_ids_preserves_uuid_identity_across_conversions` |
| Deduplication, stable order | `normalize_parent_ids()` keeps first occurrence order. | `test_normalize_parent_ids_dedupes_orders_and_drops_self` |
| No self-reference | `self_id` excluded during normalisation and serialisation. | `test_evidence_to_dict_preserves_identity_and_drops_self_parent` |
| No graph duplication | `PerceptionGraph` nodes/edges are untouched; provenance never repeats typed graph relationships. | `test_reason_perception_payload_shape_and_domain_provenance` (payload unchanged) |
| Unknown ≠ unavailable ≠ empty | `unknown` strings for unset engine/method; `None` for unavailable identity/timing/hash; `[]` for empty lineage/preprocessing/transformations. | `test_build_provenance_never_fabricates_identity` |

## 3. Lineage per service

| Service | Parent of the produced provenance | Emitted lineage artefacts |
|---------|-----------------------------------|---------------------------|
| Image (VLM) | Caller-supplied parents (e.g. a sampled frame), otherwise `[]` — a whole-image VLM call has no parent evidence and none is invented. | `AnalysisResult.provenance` |
| Document (OCR) | Caller parents, else new source evidence for the asset. | `source_evidence`; provenance `parent_evidence_ids` |
| Layout | Same pattern. | `source_evidence`; provenance |
| Colour | Same pattern. | `source_evidence`; provenance |
| Video | Caller parents, else new `video_source` evidence. | `source_evidence`, per-frame `evidence_id` + `parent_evidence_ids`, `evidence[]` (source + frames) |
| MCP video timeline | The sampled frame's `evidence_id` becomes the parent of the per-frame VLM observation (only when the real `ImageAnalysisService` is used; legacy doubles keep their original call shape). | `timeline[].parent_evidence_ids` (added only when a frame evidence id exists) |

### Video temporal lineage

- `Evidence.timestamp_ms` = the frame's **actual** `duration_ms` reported by the video processor
  (500 ms and 1500 ms in the test double), preserved in `frames[].timestamp_ms` and `evidence[]`.
- `source.duration_ms` remains the probed container duration; sampling metadata
  (`max_frames`, `requested_fps`, `frame_count`, `method`) is unchanged.
- Frame failure/empty sampling yields zero frame evidence records and keeps the source record;
  nothing is fabricated to fill the timeline.

## 4. Multi-parent outputs

- Every service accepts several parents and normalises them (`[p1, p1, p2] → [p1, p2]`).
- The pipeline record is genuinely multi-parent: run source `R` plus each component's parents.
  Example from `test_reason_aggregates_component_provenance_and_envelope`: colour, OCR, layout and
  VLM components each contribute their own source-evidence id, and the run source is included once.

## 5. Preservation through conversions and serialisation

| Path | Behaviour | Evidence |
|------|-----------|----------|
| `Finding → Claim` | `parent_evidence_ids` copied verbatim; `finding_id` UUID → `claim_id` string. | `test_propagate_parent_ids_preserves_uuid_identity_across_conversions` |
| `Claim → Finding` | Parents copied; valid UUID `claim_id` restored as the same `finding_id`. | same |
| `finding_to_claim_with_diagnostics()` | `parent_evidence_ids` now listed in `preserved_fields`. | same |
| `Provenance → ProvenanceRecord` | Parents preserved; enum/datetime stringified. | `test_provenance_record_round_trip_preserves_all_twelve_fields` |
| `ProvenanceRecord → Provenance` | Parents preserved; invalid coordinate space/timestamp fall back with diagnostics warnings, never silent invention. | same |
| `EvidenceEnvelope` | `provenance` (dict) and `provenance_record` (typed) carry identical content, including parents. | `test_envelope_carries_matching_typed_and_untyped_provenance` |
| MCP / REST | Document, colour and video responses carry the same provenance content on both transports (volatile timestamp/duration and per-run UUIDs excluded from the comparison); video frame lineage is identical. | `test_mcp_and_rest_expose_equivalent_provenance`, `test_mcp_and_rest_video_frame_lineage` |

## 6. What lineage deliberately does **not** do

- No cross-request or persistent lineage store: provenance is per-call, in-memory and serialised in
  the response. A later C phase could persist it; nothing here pre-empts that design.
- The frozen v1 `_result_to_dict()` and the v2.0 perception payload do not serialise lineage
  (backward-compatibility decision D6, with the parity tests as hard evidence). Domain objects and
  the service/REST/`reason()` payloads carry it instead.
- Reliability events (retry, timeout, deadline, cancellation) are **not** lineage. They remain C1.3
  diagnostics and never become parent/child evidence.
- PDF per-page lineage is unchanged; PDF handler extraction/redesign is C1.5 scope.
