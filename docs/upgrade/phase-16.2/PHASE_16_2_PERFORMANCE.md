# Phase 16.2 — Performance

## Method

`work/bench_16_2/measure.py` calls the real `uvie_analyze_pdf` tool through the default MCP
server registry (`build_default_server()`), with `UVIE_ALLOWED_INPUT_ROOTS=C:/UVIE/workspace`
and the project `config.yaml` (Ollama `qwen2.5vl:3b`). Wall time is measured around
`registry.call_tool`; RSS is sampled every 250 ms by a daemon thread and the peak is
reported, alongside the pre-run RSS. Raw results are in `work/bench_16_2/{case}.json`.

Hardware: Intel64 Family 6 (2 physical / 4 logical cores), 7.70 GB RAM, Windows 11
10.0.26300, Python 3.12.10. This is a low-spec CPU-only box — **the VLM numbers are CPU
inference, not GPU**.

## Measured results

| Case | Asset | Pages | Wall | Peak RSS | Per-page (min/avg/max) | VLM pages / budget |
|---|---|---|---|---|---|---|
| digital | `SET1_digital.pdf` (real) | 25 (23 digital + 2 mixed) | **0.72 s** | 116.1 MB | 0.0 / 15.9 / 245.4 ms | 0 / 7 |
| mixed | `SET3.pdf` (real) | 14 mixed | **4.30 s** | 155.7 MB | 158.1 / 213.1 / 276.1 ms | 0 / 4 |
| scanned | `SET3_scanned_p1.pdf` (derived) | 1 scanned | **96.38 s** | 170.6 MB | 96,030.9 ms | 1 / 1 |
| scanned2p | `SET3_scanned_2p.pdf` (derived) | 2 scanned | **21.65 s** | 249.0 MB | 1,747.4 / 10,481.9 / 19,216.4 ms | 1 / 1 |

Baseline RSS before each call: 56.6–57.2 MB. Peak growth: +59.5 MB (digital),
+98.5 MB (mixed), +113.9 MB (scanned 1p), +192.4 MB (scanned 2p).

## Interpretation

**Digital documents are essentially free.** 25 pages in 718 ms — 28.7 ms/page including
ingest, and the 23 native pages cost 0.0 ms each. The entire cost is the 2 mixed pages
(396 ms combined), which rasterize and run the deterministic CV pipeline.

**Mixed documents are bounded by the CV pipeline, not by the model.** 14 pages in 4.30 s
(307 ms/page) with 0 VLM calls, because every SET-3 page scored 0.1042–0.2542 against the
0.45 threshold. This is the intended behaviour: the native text channel already carries the
content, so a VLM summary would add latency without adding evidence.

**VLM is the dominant cost, by two orders of magnitude.** One scanned page took 96.4 s on
first use and 19.2 s when the model was already resident. The difference is Ollama model
loading (cold start), not page complexity: both runs used the same 612×1008 pt page,
`qwen2.5vl:3b`, and identical scores (0.5508). The 21.65 s two-page run therefore reflects
warm inference on page 1 (19.2 s) plus page 2's geometry-only processing (1.75 s), since the
budget of 1 blocked a second VLM call.

**The selective-routing budget is what makes scanned documents tractable.** A 14-page
all-scanned paper at ~19 s/page warm would be ~4.4 minutes; unbounded, a 25-page scan would
exceed the 600 s document budget. The budget (`ceil(0.25 × pages)`, capped at `pages − 1`)
plus the 0.45 threshold keeps a scan at a few pages of inference. Note that the default
600 s budget is checked between pages only, so one page can still overrun it by up to the
180 s Ollama timeout.

**RSS is modest and dominated by rasterization, not by the model.** Peak RSS stayed under
250 MB even for two full-page 200-dpi scans. The 2-page case peaked higher (249.0 MB) than
the 1-page case (170.6 MB), consistent with rasterized page images living in the process
while the pipeline runs; temp files are deleted afterwards.

## Comparison with the pre-16.2 baseline

Phase 16.1 measured a single 1024 px image at ~0.2–2 s on the deterministic path and tens of
seconds with VLM. Phase 16.2 adds no per-image overhead to that pipeline; it adds (a) PDF
ingest (~0.5–3 ms/page), (b) rasterization for non-digital pages (150–245 ms/page at 150 dpi),
and (c) the routing decision, which is pure Pillow arithmetic on a ≤256 px thumbnail and was
not measurable above noise.

## Caveats

- Single-run measurements on a shared, low-RAM machine (0.71 GB free). Treat absolute VLM
  times as an order of magnitude, not a benchmark.
- Scanned assets are derived by rasterizing real pages, so rasterization speed may differ
  slightly from a genuine scanner's JPEG-compressed input.
- `peak_rss` is process-wide and includes imported libraries present before the call; the
  growth figures above subtract the pre-call RSS.
