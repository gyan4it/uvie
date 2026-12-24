# C1.6 — Resource and Reliability Report

## 1. Resource controls

- No new heavyweight dependencies.
- No additional model instances.
- No unbounded retry loops (C1.3 retry cap 0–3 remains).
- No uncontrolled concurrent processing (`ToolRegistry._call_lock` remains).
- No unbounded graph traversal or relationship generation (typed relationships are bounded by
  perception result size).
- No unnecessary evidence duplication (parent IDs are normalized and deduplicated).
- No unsafe path handling (existing `resolve_allowed_path` remains).
- No raw internal error exposure (existing error mapping remains).
- No bypass of existing resource safeguards.

## 2. Conflict detection complexity

- Each detector uses a 10,000 pairwise comparison limit.
- When the limit is exceeded, the detector returns an indeterminate result with reason
  `comparison_limit_exceeded`.
- Valid evidence is preserved; incomplete conflict analysis is reported rather than claimed complete.

## 3. Cancellation and deadline limitations

- C1.3's documented limitation remains: synchronous `httpx.Client.post()` cannot be interrupted.
- Cancellation is cooperative at page boundaries; `cancellation_supported=False` is still reported honestly.
- No hard cancellation of in-flight inference is claimed.

## 4. Memory and resource measurements

C1.6 adds no new runtime memory burden beyond small in-memory conflict result lists. The full suite
passes on the 8 GB CPU-only host with 1841 MB free before the final run.
