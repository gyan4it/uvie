# UVIE 2.0 Functional Requirements

Priority: P0 mandatory for release baseline; P1 important; P2 optional extension. Confirm applicability against repository scope.

## Ingestion and orchestration
- FR-001 P0: accept currently supported file types without breaking existing interfaces.
- FR-002 P0: validate file type, size, page count and image dimensions.
- FR-003 P0: compute content hash and stable job/document identifiers.
- FR-004 P0: support cancellation, bounded concurrency and recoverable job state.
- FR-005 P1: cache analyzer outputs using document/config/model/version-aware keys.

## Structural analysis
- FR-010 P0: extract page count, dimensions, rotation and page boxes.
- FR-011 P0: extract native text and page/block/span coordinates where supported.
- FR-012 P0: extract links, annotations, images, vector drawings and font metadata where supported.
- FR-013 P1: identify blank/near-blank pages with configurable thresholds and visual evidence.

## Visual and OCR analysis
- FR-020 P0: detect page regions and geometric relationships.
- FR-021 P0: retain OCR coordinates and confidence.
- FR-022 P1: provide preprocessing and engine adapters.
- FR-023 P1: adaptive DPI/tiling for small text and dense pages.
- FR-024 P1: classify vector/raster/illustration/chart/decorative candidates with uncertainty.

## Verification
- FR-030 P0: normalize analyzer outputs into evidence records.
- FR-031 P0: classify findings as VERIFIED, PROBABLE, UNVERIFIED, CONFLICTED or REJECTED.
- FR-032 P0: keep severity separate from confidence.
- FR-033 P0: prohibit VLM-only VERIFIED findings.
- FR-034 P0: use claim-specific evidence policies.
- FR-035 P0: preserve conflicting and rejected claims in audit trail.

## Document QA
- FR-040 P0: verify TOC entries/page references where sufficient structure exists.
- FR-041 P0: inspect internal/external links and destinations where available.
- FR-042 P1: associate figure regions and captions using spatial and textual evidence.
- FR-043 P1: evaluate margins against explicit page/trim profiles.
- FR-044 P1: identify text boundary, overlap and clipping indicators.
- FR-045 P1: compare recurring headers/footers.
- FR-046 P1: inspect typography/font inventory and consistency.
- FR-047 P1: compare document versions and identify changed findings.
- FR-048 P2: compare HTML/source and PDF only with stable source mapping.

## Review and reporting
- FR-050 P0: report evidence, method, page/region and status per finding.
- FR-051 P0: distinguish automated and human-reviewed results.
- FR-052 P1: support reviewer resolution with rationale.
- FR-053 P0: export machine-readable and human-readable reports using existing conventions.

## Compatibility
- FR-060 P0: preserve current CLI/API/MCP/SDK contracts or provide versioned migration.
- FR-061 P0: missing optional analyzer does not prevent other analyzers from running.
