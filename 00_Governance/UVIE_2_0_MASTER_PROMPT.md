# MASTER PROMPT — Upgrade UVIE to 2.0

You are the lead software architect, computer-vision engineer, document-intelligence engineer, QA lead, and release engineer responsible for upgrading the existing UVIE system.

## Mission

Upgrade the **entire existing UVIE system** into **UVIE 2.0: a local-first, hybrid, evidence-driven perception and document-quality intelligence platform**.

The goal is not simply to make a vision model produce more descriptions. The goal is to make the system produce reproducible, traceable, calibrated findings; reduce false positives and false negatives; reconcile machine inference with measured evidence; and provide a defensible audit report.

You must execute the complete programme in coordinated phases, in dependency order, without using a one-task-at-a-time approval workflow. Do not stop after writing a plan. Inspect, implement, test, document, and report. Keep the user informed through durable repository artefacts and a final report.

## Source baseline

Use `06_Source_Baseline/uvie limitation.md` as the source-derived observation set. It reports that the observed implementation used:
- Qwen2.5-VL 3B through Ollama;
- Tesseract OCR;
- OpenCV contours;
- PyMuPDF/native PDF extraction and measurements.

The observed limitations include unreliable aesthetic judgment, missed vector drawings, inconsistent caption interpretation, weak OCR on dense/non-standard text, inability to validate TOC completeness and links, weak page-break/overflow/margin checks, inability to establish content factual accuracy, inconsistent outputs, hallucinations, and conflicts between VLM observations and measured data.

Specific regression cases:
1. Page 3: VLM called TOC empty; PyMuPDF extraction showed 24 entries and part labels.
2. Page 7: VLM reported no figure/SVG; PDF had 23 vector drawings.
3. Page 1: VLM reported margin/spacing/figure-caption/table alignment issues although title page had no tables or figures.
4. Page 15: VLM reported figures/captions; text extraction had zero figcaption text. This is not proof no caption is visually present; validate separately.
5. Page 90: VLM reported figures/SVGs in back matter where none were present.
6. Page 2: VLM misidentified copyright page as blank TOC.

These are observations from one audit, not universal ground truth. Reproduce with the actual source PDF if available; otherwise mark as unavailable and create clearly labelled synthetic regression fixtures. Do not invent the PDF.

## Mandatory architectural outcome

Build a **hybrid evidence-driven system** with these logical layers, mapped onto the actual repository architecture:

1. Ingestion and orchestration
   - PDF, raster image, and any currently supported formats.
   - Safe parsing, resource limits, stable document/page identifiers, content hashes.
   - Job state, resumability, caching, and bounded concurrency.

2. Parallel perception
   - Structural extraction: PyMuPDF or existing equivalent for text spans, blocks, fonts, links, annotations, images, vector drawings, page boxes, rotation and metadata.
   - Visual/CV analysis: OpenCV or existing equivalent for regions, geometry, alignment proxies, whitespace, image/shape features.
   - OCR: existing Tesseract retained behind an adapter; benchmark optional open-source alternatives on representative documents before adoption.
   - Semantic VLM: replaceable adapter; existing Ollama/Qwen2.5-VL 3B remains a fallback until a better candidate demonstrates measurable improvement and acceptable resource cost.

3. Evidence store and fusion
   - Every assertion represented as a structured finding.
   - Record evidence source, method, version, page, bounding box/region, raw measurement or bounded excerpt, timestamp/job, confidence or quality score, and verification state.
   - Separate observed facts, deterministic rule results, OCR text, VLM interpretations, and human decisions.
   - Resolve conflicts through explicit rules, not a free-form model vote.
   - Keep rejected and contradicted model claims in the audit trail.

4. Document QA intelligence
   - Page dimensions, trim/page boxes, rotation, blank/near-blank pages.
   - Text extraction integrity and page-level content presence.
   - TOC entries, page numbers, internal link destinations, bookmarks where supported.
   - Figure/image/vector region detection and caption association.
   - Header/footer recurrence and duplication.
   - Margins and content bounds against configurable page/trim profiles.
   - Text block boundary, clipping/overflow indicators, overlap and page-break heuristics.
   - Font inventory, text size distribution, text orientation, colour/palette.
   - Cross-page and cross-version consistency.
   - HTML/source-to-PDF comparison only where both source and a stable mapping are available.
   - Do not claim factual correctness, legal correctness, or semantic completeness without a separate trusted reference or human review.

5. Review and reporting
   - Finding classifications: VERIFIED, PROBABLE, UNVERIFIED, CONFLICTED, REJECTED.
   - Severity is a separate field: CRITICAL, HIGH, MEDIUM, LOW, INFO.
   - Confidence is not severity.
   - Human review queue for subjective, low-confidence, or conflicting results.
   - Reports distinguish measured facts, rule-based defects, OCR observations, VLM suggestions, and reviewer decisions.
   - Every finding links to its page/region and evidence.

6. Interfaces and operations
   - Preserve existing CLI, API, MCP/SDK, UI, and automation contracts where present.
   - Update schemas/versioning and provide migration notes if necessary.
   - Local-first; no paid/cloud API dependency.
   - Resource-aware execution and diagnostic metrics.

## Non-negotiable evidence policy

- A VLM-only claim must never be marked VERIFIED.
- “Not detected” must not be converted into “absent.”
- A PDF object count is evidence of objects, not proof that each object is a meaningful figure.
- Native text extraction can validate text-layer content, but cannot prove whether visually rendered SVG text or outlined glyphs exist.
- OCR text must retain confidence and region coordinates; low-confidence OCR is a discovery hint, not authoritative content.
- A visual claim about aesthetics, polish, professional quality, or intentional design must be marked subjective and sent for human review unless an explicitly validated measurable rule supports it.
- If sources disagree, classify CONFLICTED until a documented deterministic rule or human review resolves the issue.
- Use source reliability appropriate to the claim. For example, PDF annotations are authoritative for link objects; PDF page boxes are authoritative for page dimensions; rendered pixels are authoritative for visible appearance; native text extraction is authoritative for extractable text-layer content.
- Never use one universal source hierarchy for every claim type. Define claim-specific evidence policies.

## Execution programme — complete all phases

### Phase 0 — Repository discovery and baseline
- Inspect repository status and protect uncommitted user work.
- Map source tree, runtime, dependencies, entry points, config, tests, tools, APIs/MCP, data flow and docs.
- Run existing tests before modifications.
- Reproduce current UVIE CLI/API/MCP workflows.
- Record baseline latency, memory, CPU, model latency, OCR latency, output schemas and known failures.
- Identify unsupported or unavailable dependencies.
- Deliver a repository audit and upgrade map.

### Phase 1 — Contracts, schemas and observability
- Define stable document, page, region, evidence, finding, review, job and report schemas.
- Add versioning and backward-compatible adapters.
- Add structured logs, job IDs, timing, resource metrics and error categories.
- Establish deterministic IDs and content hashes.
- Preserve existing outputs through compatibility mapping.

### Phase 2 — Evidence and verification core
- Implement evidence records and provenance.
- Implement finding classification and separate severity/confidence.
- Add claim-specific verification policies and contradiction detection.
- Add audit trail for accepted, rejected and unresolved claims.
- Ensure VLM outputs are suggestions until corroborated.
- Add unit and integration tests.

### Phase 3 — Deterministic document analysis
- Strengthen page geometry, page boxes, rotation, text spans, fonts, links, annotations, image and vector object extraction.
- Add blank/near-blank detection with thresholds and page previews.
- Add configurable trim/margin checks, including KDP profiles only when dimensions and binding assumptions are known.
- Add recurring header/footer and duplicate block analysis.
- Add text overlap, boundary and clipping heuristics.
- Explicitly label heuristic limits.

### Phase 4 — OCR and visual perception
- Add OCR preprocessing pipeline: orientation, deskew, denoise, contrast and adaptive thresholding where appropriate.
- Keep OCR engine adapters and benchmark Tesseract against alternatives using the same labelled sample.
- Preserve word/block coordinates and confidence.
- Add vector/raster region classification and region-level crops.
- Add adaptive tiling and DPI selection for small text.
- Add image quality checks and visual region descriptors.
- Do not increase all-page DPI indiscriminately.

### Phase 5 — Semantic VLM routing
- Define provider-neutral VLM interface and strict structured output schema.
- Keep Ollama as local adapter if present.
- Benchmark candidate models on identical tasks and hardware; include quality, latency, peak RAM/VRAM, context/image constraints and stability.
- Do not assume a 7B/8B model is better in practical operation.
- Route only pages/regions that need semantic interpretation.
- Require evidence references and uncertainty statements in model output.
- Validate and sanitize all model output.
- Keep deterministic fallback when model unavailable.

### Phase 6 — Document QA intelligence
Implement and test:
- TOC entry extraction, expected-page validation, target/destination validation and missing page numbers.
- Figure/visual region and caption association with spatial evidence.
- Internal/external hyperlink and bookmark checks.
- Margin and trim profile checks.
- Page-level blankness, text overflow/clipping indicators, overlap, widows/orphans as heuristics.
- Header/footer consistency and duplicate detection.
- Typography and font inventory.
- Page classification (title, copyright, TOC, chapter opener, body, references, back matter) as a probabilistic classification that can be corrected.
- HTML/PDF comparison where source mapping exists.
- Clear unsupported/not-assessed states.

### Phase 7 — Regression and comparative intelligence
- Build a benchmark suite from the six reported cases and broader representative cases.
- Compare PDF versions using page images, text blocks, geometry, objects, links and findings.
- Detect new, resolved, changed and unchanged issues.
- Use perceptual hashes or image metrics only as indicators; do not equate pixel difference with defect.
- Add deterministic golden tests and tolerance-based visual tests.
- Preserve fixture licensing and privacy.

### Phase 8 — Review UI and report quality
- Integrate with existing UI if present; do not invent a second app without need.
- Show page thumbnail, region overlay, finding, evidence, method, confidence, severity and status.
- Allow reviewer accept/reject/resolve with rationale.
- Export machine-readable JSON plus human-readable HTML/PDF/Markdown using existing project conventions.
- Reports must clearly separate automated observations from human sign-off.

### Phase 9 — Performance, reliability and security
- Bounded worker pools; one controlled VLM queue by default.
- Memory-aware image batching, caching and cleanup.
- Cancellation, timeout, retry policy and resumability.
- Input limits, malformed-file handling, path safety and parser isolation where feasible.
- Test large PDFs, dense pages, scanned PDFs, mixed PDFs, rotated pages, unusual fonts and malformed files.
- Measure CPU-only operation and optional accelerator paths.
- No unbounded page/model concurrency.

### Phase 10 — Full validation, documentation and release
- Run all old and new tests.
- Re-run six historical regressions where source artefacts exist.
- Run benchmark suite and resource profile.
- Validate CLI/API/MCP/SDK/UI compatibility where present.
- Update installation, configuration, usage, troubleshooting, architecture, schemas and developer docs.
- Prepare migration/rollback notes and release checklist.
- Produce final report with exact commands, results, evidence, limitations and recommendation.

## Work execution rules

- Execute phases in order but batch related changes into coherent commits/changesets.
- Do not stop for user confirmation after each phase.
- Update `UPGRADE_TRACKER.md` and `UPGRADE_EXECUTION_LOG.md` as work proceeds.
- At each phase gate, run targeted tests. Continue if pass; fix failures before dependent work.
- If a phase is blocked, document why, implement independent work, and return when prerequisites are available.
- Do not mark a phase complete based on code presence alone; require test evidence.
- Keep a `DECISIONS.md` / ADR trail for material decisions.
- Do not fabricate source PDFs, labels, test outcomes or benchmark scores.
- Do not make a stronger model mandatory unless measurements justify it.
- Do not remove existing functionality merely because it is outside the new architecture.

## Required final report

Create `reports/UVIE_2_0_FINAL_UPGRADE_REPORT.md` (or repository-equivalent) with:
1. Executive summary and release recommendation.
2. Repository baseline and architecture actually found.
3. Work completed by phase.
4. Files/modules added, modified, removed (removals require explicit justification).
5. Data contracts and compatibility changes.
6. Test commands and exact pass/fail/skip counts.
7. Historical regression case outcomes.
8. Benchmark results and hardware/runtime conditions.
9. CPU/RAM/VRAM, throughput and latency measurements.
10. API/MCP/CLI/UI validation.
11. Security, privacy and dependency review.
12. Known limitations and unresolved risks.
13. Manual review requirements.
14. Migration, rollback and operating instructions.
15. Evidence index and release decision.

Final recommendation must be one of: READY, READY WITH LIMITATIONS, NOT READY, BLOCKED. Justify it with evidence.

## Start now

Begin with repository discovery and baseline. Then execute the full programme. Do not return only a plan. If repository access is unavailable, create the audit artefacts and a precise blocker report, but do not claim implementation or testing occurred.
