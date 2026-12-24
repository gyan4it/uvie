# C1.5 — Evidence Lineage Report

Scope: how PDF document, page, native text, raster image and OCR evidence lineage is created,
preserved and serialised in UVIE 2.2.1 after C1.5. Authoritative types remain Phase B `Evidence`
(UUID identity + `str_id`) and `Provenance` (`parent_evidence_ids`).

## 1. Lineage model

```
PDF file
  -> Source PDF Evidence S (kind="pdf_source", stable UUID from source hash or per-run root)
       -> Page Evidence P_n (kind="pdf_page", parent=[S], coordinates in PDF points)
            -> Native text evidence N_n_i (kind="pdf_text", parent=[P_n], bbox in PDF points)
            -> Raster image evidence R_n (kind="page_image", parent=[P_n], pixel dimensions)
                 -> OCR evidence O_n_i (kind="ocr_text", parent=[R_n], pixel bbox, text excerpt)
```

The document-level `evidence` list is `[S] + all page/native/raster/OCR records`, with no duplicates.
Each page result also carries its own `evidence` list. Every referenced parent is emitted in the
same response, so lineage is resolvable without external state.

## 2. Identity rules

- Source identity is derived from the real SHA-256 of the PDF when available; otherwise an explicit
  per-run root is generated and reported as `evidence_identity: {"stable": false, "basis": "per_run"}`.
- Page identities use `uuid5(namespace, root:page:N)`, so repeated processing of the same PDF yields
  the same page identities.
- Native text, raster and OCR identities are derived from the same root and include their page and
  index, so they are stable for the same source and extraction parameters.
- `MediaAsset.asset_id` and `source_evidence.evidence_id` are derived from the same root, preserving
  source document identity.
- No arbitrary `uuid4()` page identity is used when a stable root exists.

## 3. Page-to-document lineage

- `page["parent_evidence_ids"] == [source_evidence_id]`.
- Every native text block carries `evidence_id` and `parent_evidence_ids == [page_id]`.
- `page["evidence_id"]` is the stable page evidence identity.
- Document-level provenance parents the source evidence.
- Duplicate parent IDs and self-references are rejected by `normalize_parent_ids()`.

## 4. Derived evidence lineage

- Raster evidence parents the page evidence and records actual pixel width/height and raster DPI.
- OCR evidence parents the raster evidence when OCR ran; otherwise it is absent rather than fabricated.
- OCR text excerpt is the actual extracted text.
- Page perception remains unchanged; evidence records are additive and do not mutate the v2.0 payload.

## 5. Provenance

- Document and page `Provenance` use `engine="pymupdf"`, `adapter="PdfIngestor"`,
  `coordinate_space=CoordinateSpace.PDF_POINTS`.
- `model_id` and `model_digest` are `None`: PDF processing is extraction/rule-based and no model
  inference is claimed.
- `source_hash` is the real content hash when available.
- `duration_ms` is the measured processing duration.
- `transformation_history` contains only actual transformations:
  - `native_text_extraction`
  - `page_rasterization:raster_dpi=N`
  - `page_image_perception`
  - `ocr_extraction`
  - `vlm_image_analysis`
- Provenance survives `ProvenanceRecord` typed serialization and JSON serialization.

## 6. Validation

- `EvidenceValidator` validates every document-level and page-level `Evidence` record.
- Page and document `evidence_validation` reports `is_valid` and `is_eligible`.
- No PDF evidence is promoted into measured fusion evidence; fusion behavior is unchanged.

## 7. Partial and failed evidence

- Per-page failures preserve valid pages and their evidence.
- Raster limit failures preserve the native text evidence and record the page as failed.
- Partial deadline results preserve completed page evidence.
- Failed OCR does not destroy the page; the page remains completed when visual perception succeeds.
- No successful analysis is fabricated for failed pages.

## 8. Limitations

- Evidence identities are stable per source content, not across different files or changed content.
- Large PDFs without a source hash use per-run identities.
- Native text span identity depends on extraction order and content; changed OCR or extraction output
  changes derived identities as expected.
- OCR evidence is only created when OCR text blocks are present.
- Page image evidence is only created when rasterization succeeds.
- No persistent evidence store or cross-request lineage exists.
- PDF per-page perception evidence remains in the v2.0 perception payload unchanged; PDF provenance
  is additive at document and page level only.
