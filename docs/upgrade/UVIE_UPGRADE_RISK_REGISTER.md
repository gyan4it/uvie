# UVIE Upgrade Risk Register (Phase 0)

| ID | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | Weakening path security during staging | Medium | High | Keep default-deny; explicit project registration; preserve PATH_NOT_ALLOWED code |
| R2 | Schema changes break MCP consumers | Medium | Medium | Versioned schema + adapter layer; preserve legacy fields |
| R3 | VLM timeouts on large images | High | Medium | Adaptive resolution/tiling; partial results on timeout |
| R4 | Heavy dependency install (memory/disk) | Low | Medium | Explain impact; install only if approved; prefer existing deps |
| R5 | Multiple VLM workers overload 8 GB RAM | Medium | High | Default 1 VLM worker; configurable limits |
| R6 | Silent failures (bare except) | Medium | Medium | Replace bare except with logged, typed errors |
| R7 | Broken layout path (missing Observation) | High | Low | Fix import in Phase 1/2; document as known defect |
| R8 | No lockfile / dependency CVEs | Medium | Medium | Run pip-audit; add lockfile |
| R9 | Placeholder tools mislead users | Low | Low | Document; implement or clearly mark unsupported |
| R10 | Cloud/paid API temptation | Low | High | Enforce local-first; no cloud without approval |