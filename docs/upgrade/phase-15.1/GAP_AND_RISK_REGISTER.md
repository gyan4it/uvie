# Gap and Risk Register (Phase 15.1)

## Critical
None.

## High
None.

## Medium
1. **Upgraded primitives not wired into MCP/REST** — PolicyTaskRouter, EvidenceFusion, PerceptionResult v2, PerceptionGraph, JobQueue, CacheManager, Tiling, and DocumentRecreationAudit are standalone; MCP still uses DefaultTaskRouter and legacy output. (Confirmed)
2. **Project roots stored separately** from config (`~/.uvie/project_roots.json` vs YAML/env). (Confirmed)
3. **SSIM simplified** — uniform-window implementation, not scikit-image. (Confirmed)
4. **Quality analysis advisory only** — does not trigger preprocessing. (Confirmed)
5. **Resource monitoring incomplete** — peak RAM not tracked in job manifests. (Confirmed)
6. **VLM full-resolution timeout** — adaptive tiling not wired into analysis pipeline. (Confirmed)
7. **Document audit text mismatch** — 86 missing / 38 extra lines due to table-cell vs paragraph granularity (content present, not loss). (Confirmed)

## Low
1. **DOCX metadata stale** — cosmetic, unrelated to UVIE. (Confirmed)
2. **OCR heuristic false positives** — "overexposed" on white document pages. (Observed)
3. **Layout region_count 1 on blank-ish pages** — adaptive threshold helps but not perfect. (Observed)
4. **No progress bars** for long CLI operations. (Observed)
5. **No distributed queue** — in-process only. (By design)

## Recommended next phase
Wire upgraded primitives into MCP/REST services (PolicyTaskRouter, EvidenceFusion, PerceptionResult v2, Tiling, JobQueue/Cache, DocumentRecreationAudit), add project-root registration to config, and implement adaptive preprocessing triggered by quality analysis.