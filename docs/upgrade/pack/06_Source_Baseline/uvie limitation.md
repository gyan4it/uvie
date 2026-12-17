# UVIE Limitations — Observed During Book 1 EN Audit (2026-12-11)

## Scope
This file documents the practical limits of the UVIE perception system (`uvie_analyze_pdf` and `uvie_analyze_image`) as observed during the audit of `BOOK_1_EN/book1_en_print_ready.pdf` (99 pages, KDP 8.5×11) and its rendered page images. It is intended as an upgrade guide, not a defect report.

## 1. Model and runtime
- **VLM backend**: `qwen2.5vl:3b` (Ollama) — small vision-language model.
- **OCR backend**: Tesseract (confidence often < 0.7; many blocks unverified).
- **CV backend**: OpenCV contours (region boxes, no semantics).
- UVIE is a **measurement + model-inferred perception tool**, not a human-quality visual reviewer.

## 2. What UVIE can do reliably (measured)
- Page dimensions, rotation, classification (digital/scanned/mixed), page count.
- Native text extraction on digital PDFs (matches PyMuPDF output).
- Basic layout geometry: margins, content bbox, region counts, overlap, blank-area ratio.
- Color palette (median-cut, 8 colors) with pixel shares.
- OCR text blocks with bounding boxes and confidence scores.
- Detecting the presence/absence of large structural elements (headings, tables, figures) at low confidence.

## 3. What UVIE cannot do reliably (limits observed)
### A. Visual judgment / aesthetics
- Cannot judge professional print quality, typography balance, or visual polish.
- Cannot reliably detect subtle spacing, orphan/widow lines, or alignment issues.
- Model-inferred summaries often contain **generic or contradictory claims** (e.g., "no tables/figures on title page" flagged as margin issues).
- Cannot distinguish intentional design choices from defects.

### B. Figure and caption detection
- `uvie_analyze_image` sometimes reports **no figure/SVG visible** even when vector drawings are present (page 7: 23 drawings, model said none).
- Figure captions may be reported as present or absent inconsistently; text-layer verification is more reliable.
- Cannot reliably read small text inside SVGs (e.g., chart labels, node text).

### C. OCR accuracy
- Tesseract produces many low-confidence blocks (confidence < 0.5).
- Garbled text is common on dense pages; OCR is a discovery aid only.
- Cannot read text in non-standard fonts, rotated text, or text with complex kerning.

### D. TOC and navigation
- Cannot verify TOC completeness or correctness beyond "entries are listed."
- Cannot verify internal links (hyperlinks) or clickability.
- Cannot detect missing page numbers in TOC entries.

### E. Page-level layout issues
- Cannot reliably detect page-break problems, widows, orphans.
- Cannot detect text overflow or clipping in complex layouts.
- Cannot verify margin correctness against KDP specs (8.5×11 trim).
- Cannot detect duplicate header/footer lines reliably (sometimes says "no duplicates" when extraction shows duplicates).

### F. Content accuracy
- Cannot verify factual correctness, legal citations, or table values.
- Cannot detect missing content or incomplete sections.
- Cannot compare HTML vs PDF rendering fidelity beyond surface-level checks.

### G. Consistency
- Results vary between calls (same image, different output).
- Model may hallucinate findings not present in the image.
- Conflicts between UVIE and measured data (e.g., UVIE says "blank TOC" but text extraction shows 24 entries) are common.

## 4. Recommended upgrades (to improve UVIE utility)
1. **Replace VLM with a stronger model** (e.g., 7B+ vision model) for better visual reasoning.
2. **Add a verification layer**: cross-check UVIE findings against PyMuPDF text extraction and DOM structure.
3. **Improve OCR**: use a higher-quality OCR engine or fine-tune Tesseract for the book's fonts.
4. **Add structured checks**: verify TOC entries against HTML source, check caption count vs figure count, validate page numbers.
5. **Add deterministic checks**: margin verification, page-size check, link count, empty-page detection (already partially done via PyMuPDF).
6. **Add human-in-the-loop**: flag pages for manual review when UVIE confidence is low or findings conflict with measured data.
7. **Support larger images**: current tile bound (8) may miss details; increase DPI for small text.
8. **Add multi-page comparison**: compare pages across versions to detect regressions.

## 5. Evidence from this session (specific examples)
- **TOC page (page 3)**: UVIE said "TOC is empty/no entries" but PyMuPDF text extraction showed 24 chapter entries + part labels. UVIE was wrong.
- **Page 7 (Chapter 2 start)**: UVIE said "no figure/SVG visible, no caption" but the page has 23 vector drawings (SVG rendered as drawings). UVIE missed the figure.
- **Page 1 (title page)**: UVIE flagged "margin/spacing/figure-caption/table-alignment issues" but the title page has no tables or figures. UVIE hallucinated.
- **Page 15 (figure page)**: UVIE said "figures and captions visible" but PyMuPDF text extraction found 0 figcaption text. UVIE may have been reading the SVG internal text, which is not extractable.
- **Page 90 (back matter)**: UVIE said "figures and SVGs visible" but the back matter has no figures. UVIE hallucinated.
- **Page 2 (copyright)**: UVIE said "TOC page blank" but it was the copyright page. UVIE misidentified the page.

## 6. Conclusion
UVIE is useful as a **first-pass automated perception aid** but should **never be treated as a final visual judge**. All UVIE findings must be corroborated by:
- PyMuPDF text/object extraction (measured).
- HTML/CSS source inspection (measured).
- Human visual review (required for final sign-off).

For the Book 1 EN audit, UVIE helped identify potential issues (blank TOC, missing figures) but also produced false positives and hallucinations. Final visual sign-off still requires human review of rendered page images.
