# UVIE 2.0 Test and Benchmark Plan

## Test layers
1. Unit: schemas, geometry, rules, parsers, thresholds, conflict resolution.
2. Integration: PDF ingestion, analyzer adapters, evidence fusion, report generation.
3. Contract: CLI/API/MCP/SDK output and backward compatibility.
4. Regression: six observed Book 1 cases plus broader labelled cases.
5. Performance: time, peak RAM/VRAM, CPU, throughput, queue depth, cache hit rate.
6. Robustness/security: malformed files, huge dimensions, encrypted PDFs, invalid paths, cancellation and timeouts.
7. Human evaluation: subjective visual quality and difficult OCR/figure cases.

## Historical cases to include
- TOC page 3: 24 entries extracted; model said empty.
- Chapter opener page 7: 23 vector drawings; model said no figure/SVG.
- Title page 1: model asserted unrelated table/figure alignment issues.
- Figure page 15: model caption claim conflicts with zero extracted figcaption text; visually inspect rather than assume absence.
- Back matter page 90: model asserted figures/SVGs where none were observed.
- Copyright page 2: model misidentified it as blank TOC.

If the actual audited PDF is not available, create synthetic fixtures that test the underlying failure mode and label them synthetic. Do not claim exact historical reproduction.

## Dataset strata
- digitally generated PDFs;
- scanned PDFs;
- mixed native/OCR PDFs;
- dense pages and small text;
- vector-heavy diagrams;
- raster images and charts;
- rotated pages;
- unusual fonts/outlined text;
- tables and multi-column layouts;
- title/copyright/TOC/chapter opener/back matter;
- malformed and resource-intensive files.

## Metrics
- Precision, recall and F1 for labelled region/figure/caption/TOC detection.
- Character/word error rate for OCR.
- Exact agreement for page count, dimensions, rotation and link object extraction.
- False-positive and false-negative counts by finding type.
- Calibration metrics only if confidence is presented probabilistically.
- Median and p95 latency; peak RAM/VRAM; pages/minute; failure and retry rates.

## Acceptance thresholds
Set numerical thresholds only after baseline dataset and annotation quality are known. Do not invent a universal accuracy target. At minimum:
- deterministic page metadata must match the reference extraction exactly within documented numeric tolerance;
- every finding must have provenance;
- no VLM-only finding may be VERIFIED;
- no silent failure or unlabelled skipped analyzer;
- no uncontrolled memory/concurrency growth;
- no unexplained regression in existing supported interfaces.

## Benchmark report must record
Hardware, OS, runtime, library versions, model tag/hash, quantization, OCR engine/version, DPI, input page count, configuration, cold/warm state, CPU/RAM/VRAM, elapsed time, result counts, metric definitions and limitations.
