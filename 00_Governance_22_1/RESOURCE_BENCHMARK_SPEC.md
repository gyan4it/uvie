# Resource and Performance Benchmark

Measure UVIE RSS/peak, Ollama RSS/peak, system used/free RAM, CPU utilization, GPU if present, cold/warm latency, throughput, timeouts and counts of empty/malformed/failed outputs and valid claims.

Protocol: single worker; sample before Ollama, after model load, during inference and after completion; fixed asset and prompt; distinguish cold and warm runs; avoid overlapping tests; record sampling interval and method; stop safely under memory pressure.

Report median/p95 only when sample size supports it; otherwise show individual observations. Do not call the workload lightweight based only on UVIE's own process RSS. Establish measured baseline before setting hard resource thresholds.
