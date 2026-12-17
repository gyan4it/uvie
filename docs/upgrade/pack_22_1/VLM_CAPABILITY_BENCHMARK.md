# VLM Capability Benchmark

## Fixed categories
| ID | Category | Expected task |
|---|---|---|
| V01 | Simple photo/object | Identify obvious subject and visible attribute |
| V02 | Diagram/flowchart | Identify components, labels and relationships |
| V03 | Chart/table | Identify type, labels and directly visible value/relationship |
| V04 | Dense page crop | Distinguish heading, body, figure and caption |
| V05 | Full page | Describe major regions without inventing elements |

Use authorized synthetic, user-owned or public-domain assets. Manually review expected findings before runs. Record asset ID, source/license, dimensions, checksum and annotation version. Keep private source documents out of Git and this package.

Run at least three repetitions/category where safe. Fix model options and record prompt version, digest, dimensions, payload size, cold/warm state, latency and outcome. Do not silently retry.

Score each expected observation TP/FN and each unsupported assertion FP; use PARTIAL where appropriate. Calculate precision/recall only when annotations support it and state sample size.

Capability labels: RELIABLE, CONDITIONAL, ADVISORY, UNSUPPORTED, NOT TESTED. Output length is not an accuracy metric.
