# Real-World Test Results (Phase 15.1)

## Input
- Source PDF: `QP ACCOUNTANCY (055) CLASS 12 COMMON EXAMINATION SET-3.pdf` (14 pages, authorized).
- Rasterized page 1: `C:\UVIE\workspace\phase15.1\page1.png` (1530×2520).

## Results

| Capability | Result | Evidence |
|---|---|---|
| PDF ingestion | VERIFIED — 14 pages, page 1 "mixed", 66 text spans | realworld_results.json |
| Image quality | VERIFIED — blur 4449.23, brightness 243.03, contrast 49.26; recommends overexposure | realworld_results.json |
| Layout geometry | VERIFIED — 88 regions, content bbox [56,75,1386,2442], margins measured, 14 H-lines, 4 V-lines, table_grid=true, skew -2.99 | realworld_results.json |
| OCR (Tesseract 5.4.0) | VERIFIED — 478 spans, 32 uncertain, coordinate_space pixel, provenance present | realworld_results.json |
| Tiling | VERIFIED — 8 tiles covering 1530×2520 | realworld_results.json |
| Image comparison | VERIFIED — identical images: pixel_difference 0.0, SSIM 1.0 | realworld_results.json |
| Job queue | VERIFIED — 3/3 pages completed, no failures | realworld_results.json |
| Cache | VERIFIED — hit confirmed | realworld_results.json |
| Document audit | PARTIALLY VERIFIED — 0 old-name, 14 new-name, 12 source tables, 12 docx tables, header empty; text_missing 86 (granularity) | realworld_results.json |
| VLM | VERIFIED — qwen2.5vl:3b responds on 0.25× image in ~102.7s | vlm_test.py output |

## Notes
- Layout geometry improved after foreground-mask fix (adaptive threshold for light backgrounds).
- Image quality flags "overexposed" because the page is mostly white; this is a heuristic false positive for documents.
- Document audit text mismatch is granularity (table cells vs paragraphs), not data loss.