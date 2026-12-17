# UVIE 2.0 Non-Functional Requirements

- NFR-001 Local-first: core workflows must operate without paid APIs or cloud inference.
- NFR-002 Open-source-first: dependencies must have reviewed licences and be documented.
- NFR-003 Resource bounded: concurrency, image dimensions, page count, memory and execution time have configurable limits.
- NFR-004 Reliability: analyzer failures are isolated and visible; partial results are clearly labelled.
- NFR-005 Reproducibility: same input, versions and configuration should yield deterministic structural measurements and stable rule outcomes.
- NFR-006 Traceability: every finding links to evidence, analyzer/rule version and source location.
- NFR-007 Security: validate untrusted files, prevent path traversal, limit parser resource exhaustion and sanitize logs.
- NFR-008 Privacy: document content remains local; avoid unnecessary full-text logging.
- NFR-009 Maintainability: analyzer adapters, rules and report renderers have independent interfaces.
- NFR-010 Accessibility/usability: review UI, if present, makes evidence and uncertainty understandable.
- NFR-011 Backward compatibility: existing supported interfaces remain stable or are versioned.
- NFR-012 Observability: timings, errors, resource use, model identity and skipped stages are reportable.
