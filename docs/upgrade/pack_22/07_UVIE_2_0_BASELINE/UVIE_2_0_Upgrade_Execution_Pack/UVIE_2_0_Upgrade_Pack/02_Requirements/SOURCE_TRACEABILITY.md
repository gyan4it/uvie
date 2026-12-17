# Source-to-Specification Traceability

| Source observation | Upgrade response |
|---|---|
| Small Qwen2.5-VL 3B model | Replaceable VLM adapter and benchmark-gated alternatives |
| Tesseract low confidence | OCR preprocessing, adapters and labelled benchmark |
| OpenCV contours lack semantics | Region classification plus semantic suggestions and verification |
| Aesthetic judgment unreliable | Human review for subjective visual sign-off |
| Vector drawings missed | PDF drawing extraction plus rendered region analysis |
| Caption detection inconsistent | Text/object/geometry association with uncertainty |
| TOC/link validation weak | Deterministic TOC and destination checks |
| Margin/overflow/page-break issues | Configurable geometric rules and heuristics |
| Content accuracy unsupported | Trusted-reference/human validation; no unsupported factual claims |
| Inconsistent/hallucinated findings | Provenance, claim-specific policies, contradiction states |
| Larger images/tile bound | Adaptive DPI, tiling and region crops |
| No multi-page comparison | Versioned structural and visual regression |
