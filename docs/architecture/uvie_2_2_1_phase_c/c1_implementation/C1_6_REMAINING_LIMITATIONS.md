# C1.6 — Remaining Limitations

Status: **PASS WITH LIMITATIONS**.

## 1. Conflict detection is conservative and rule-based

- Spatial conflicts require compatible coordinate spaces and explicit boxes.
- Semantic conflicts require aligned entity/property fields and supported units.
- Temporal conflicts require actual timestamps or intervals.
- Unsupported comparisons are reported as indeterminate, not as conflicts.
- No LLM or paid API is used.

## 2. Typed fusion output is additive

- The legacy dictionary output remains primary.
- Typed conversion is explicit; no forced consumer migration occurred.

## 3. Typed relationships are limited to supported semantics

- Only `located_in`, `supports`, `derived_from` and `same_as` are constructed.
- Legacy spatial relations remain string edges.
- No typed relationship is created from unsupported assumptions.

## 4. Cancellation remains cooperative

- In-flight synchronous HTTP requests cannot be interrupted.
- `cancellation_supported=False` remains honest.

## 5. JobQueue reliability remains deferred

- JobQueue reliability and temp-file crash recovery are not addressed in C1.6.
- Database schema changes remain out of scope.

## 6. REST PDF parity remains absent

- No REST PDF endpoint was added.
- PDF analysis remains MCP-only through the shared application service.

## 7. End-to-end live model testing is limited

- No live Ollama server run was required for C1.6.
- Mocked transport tests distinguish service-level behavior from live model quality.

## 8. Explicitly out of scope

- Release deployment or production publishing.
- New development phase work.
- Commit creation.
- Major application architecture rewrite.

## 9. STOP condition

C1.6 is complete. Wait for explicit authorization before release engineering or deployment.
