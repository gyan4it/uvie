# Risk Register

| ID | Risk | Impact | Mitigation / trigger |
|---|---|---|---|
| R01 | Wrong image/payload reaches Ollama | High | Audit payload metadata and image attachment |
| R02 | Stream/response parser loses output | High | Compare raw and extracted response |
| R03 | Model lacks task capability | High | Isolated labelled benchmark; declare limits |
| R04 | Prompt too broad | Medium | Narrow single-task controlled experiments |
| R05 | Parser rejects usable output | High | Inspect raw response and parser boundary |
| R06 | False claim enters fusion | Critical | Provenance, schema validation, unverified status |
| R07 | Memory pressure | High | Single-worker measurement and safe stop |
| R08 | Deterministic regression | High | Baseline and regression tests |
| R09 | Sensitive data leaks to logs | Critical | Redaction, bounded logs, synthetic assets |
| R10 | Scope creep | Medium | Enforce release scope and decision log |
