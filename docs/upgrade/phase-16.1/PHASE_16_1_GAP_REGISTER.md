# Phase 16.1 — Gap Register

## Open items
1. **Staging not auto-invoked in `_handle_analyze_image`** — StagingManager/ProjectRootRegistry remain primitives; path security preserved via `_resolve_asset`. Future phase may auto-stage.
2. **Image quality analyzer document-awareness** — "overexposed" false positive on white document pages (pre-existing, documented in Phase 15.1 D3).
3. **OCR preprocessing** — "basic" threshold may hurt some images; not auto-triggered by quality analysis.
4. **SSIM** — simple uniform-window implementation (pre-existing).
5. **Resource monitoring** — no per-operation RSS tracking beyond manifest fields.
6. **VLM full-resolution** — not tested (would time out); tiling not wired to VLM calls.
7. **Project roots stored separately** — `~/.uvie/project_roots.json` vs config.

## Deferred (out of scope for 16.1)
- PDF integration (Phase 16.2).
- Video integration.
- Staging auto-invocation.
- Document-aware quality thresholds.
