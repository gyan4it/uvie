# 10 — Final Engineering Decision

**Document:** UVIE 2.2.1 Engineering Correction Specification  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`  
**Commit:** `77f57cd7ad4359adb3761015608520e566f14b51`

---

## 1. Overall Architectural Verdict

**UVIE 2.2.1 is a functional but architecturally fragmented system.** It provides a complete deterministic perception pipeline (CV, OCR, PDF, layout, color, quality) with a Vision Inference Reliability Layer (VIRL) that is defined but not wired into production. The most significant defect is the existence of two orchestration paths (MCP unified pipeline vs REST VLM-only) that produce different results for the same input.

The system is **not production-ready** as-is due to:
1. Transport adapters contain business logic (violating separation of concerns).
2. Domain has duplicate types with no canonical contract.
3. Core services (VisualReasoningOrchestrator, VIRL) are defined but unused.
4. Error handling silently swallows failures.
5. No evidence integrity enforcement in production.

However, the system has a **strong foundation**: 423 tests pass, deterministic sensors are reliable, security is default-deny, and the VLM inference path works (with limitations). The correction plan is well-defined and achievable in 18-26 days.

---

## 2. Critical Blockers (must fix before production)

| # | Blocker | Defect | Phase |
|---|---|---|---|
| 1 | Two orchestration paths produce different results | DEF-001 | C |
| 2 | Transport adapter contains business logic | DEF-003 | C |
| 3 | Domain has duplicate types (BoundingBox/BBox, Finding/Claim, Evidence/Provenance) | DEF-004, DEF-005, DEF-006 | A |
| 4 | Status enum incomplete (only 2 of 8 needed values) | DEF-014 | A |
| 5 | VisualReasoningOrchestrator defined but never instantiated | DEF-009 | C |
| 6 | Best-effort exception swallowing hides failures | DEF-013 | C/E |
| 7 | Temp file leak on crash | DEF-008, DEF-026 | E |

---

## 3. Recommended Implementation Order

1. **Phase A (Domain contracts)** — 2-3 days. Eliminate duplicate types. No behavior change. Low risk.
2. **Phase B (Application services)** — 3-4 days. Consolidate routers, fix cache, improve services. Medium risk.
3. **Phase C (Canonical orchestration)** — 5-7 days. Extract pipeline from transport. High impact, high risk.
4. **Phase D (Evidence integrity)** — 3-4 days. Wire VIRL, fusion, envelope. Medium risk.
5. **Phase E (Reliability/security)** — 2-3 days. Fix cleanup, errors, pooling. Low risk.
6. **Phase F (Integration/acceptance)** — 3-5 days. Verify everything. No code changes.

**Start with Phase A.** It has the lowest risk and highest foundational value. Domain contract changes enable all subsequent phases.

---

## 4. Unresolved Decisions

| # | Question | Options | Recommendation |
|---|---|---|---|
| 1 | Should `Claim` and `Finding` be fully merged or kept as aliases? | Full merge vs alias | Alias (lower risk, preserves backward compat). |
| 2 | Should `PerceptionResult` replace `AnalysisResult` entirely? | Replace vs coexist | Coexist (additive, Phase F+ for removal). |
| 3 | Should VIRL be wired into every VLM call or only on demand? | Always vs opt-in | Always (evidence integrity is non-negotiable). |
| 4 | Should the global lock be replaced with a proper queue? | Keep lock vs queue | Keep lock for now (single-user, CPU-only). Revisit if multi-user. |
| 5 | Should REST gain all 11 MCP tools or only the 5 current ones? | Full parity vs subset | Full parity (consistency requirement). |
| 6 | Should `DefaultTaskRouter` be deleted or deprecated? | Delete vs deprecate | Deprecate (tests may reference it). |

---

## 5. Implementation Readiness Assessment

| Gate | Status | Evidence |
|---|---|---|
| Every P0 defect has a proposed resolution | ✅ Yes | 05_DEFECT_CORRECTION_REGISTER.md (8 P0 defects) |
| Every proposed correction has a source location | ✅ Yes | File + line cited for each defect |
| Every new contract has an identified consumer | ✅ Yes | 03_TARGET_ARCHITECTURE.md (component responsibilities) |
| No duplicate orchestration path remains unexplained | ✅ Yes | DEF-001 documents both paths |
| Existing functionality has preservation requirements | ✅ Yes | 09_MIGRATION_AND_BACKWARD_COMPATIBILITY.md |
| Every implementation phase has measurable acceptance criteria | ✅ Yes | 06_IMPLEMENTATION_ROADMAP.md |
| Resource constraints are considered | ✅ Yes | 08_RESOURCE_AND_PERFORMANCE_POLICY.md |
| Backward compatibility risks are documented | ✅ Yes | 09_MIGRATION_AND_BACKWARD_COMPATIBILITY.md (Section 6) |
| All uncertain findings are explicitly labelled | ✅ Yes | 01_BASELINE (Section 2.4: SUS-001 to SUS-004) |

---

## 6. Specification Documents Created

| # | Document | Purpose |
|---|---|---|
| 01 | `01_BASELINE_AND_AUDIT_VERIFICATION.md` | Repository baseline, verified findings, discrepancies |
| 02 | `02_CURRENT_ARCHITECTURE_AND_DEPENDENCY_MAP.md` | Current architecture, dependency map, bottlenecks |
| 03 | `03_TARGET_ARCHITECTURE.md` | Proposed canonical architecture, data flow, diagram |
| 04 | `04_CANONICAL_DOMAIN_CONTRACTS.md` | Domain entities, geometry, evidence, status, serialization |
| 05 | `05_DEFECT_CORRECTION_REGISTER.md` | 26 defects with root cause, correction, tests, acceptance |
| 06 | `06_IMPLEMENTATION_ROADMAP.md` | 6 phases, 18-26 days, entry/exit criteria |
| 07 | `07_TESTING_AND_ACCEPTANCE_PLAN.md` | Unit, integration, security, evidence, cleanup, performance tests |
| 08 | `08_RESOURCE_AND_PERFORMANCE_POLICY.md` | Memory budget, image/video limits, VLM concurrency, cleanup |
| 09 | `09_MIGRATION_AND_BACKWARD_COMPATIBILITY.md` | Legacy interfaces, replacements, deprecation, risks |
| 10 | `10_FINAL_ENGINEERING_DECISION.md` | Verdict, blockers, implementation order, readiness |

---

## 7. Defect Summary

| Severity | Count | IDs |
|---|---|---|
| P0 (Critical) | 3 | DEF-001, DEF-002, DEF-003 |
| P1 (High) | 12 | DEF-004 to DEF-011, DEF-014 to DEF-017 |
| P2 (Medium) | 11 | DEF-012, DEF-013, DEF-018 to DEF-022, DEF-024 to DEF-028 |
| Removed | 1 | DEF-023 (not reproducible) |
| **Total active** | **25 unique** (2 aliases) | |

---

## 8. Confirmation

- **No source code was modified during this investigation.**
- **No dependencies were installed.**
- **No models were downloaded.**
- **No expensive inference was run.**
- **Git working tree is clean** (0 uncommitted changes).
- **All 10 specification documents created** in `docs/architecture/uvie_2_2_1_correction/`.

---

## 9. Recommended Implementation Starting Point

**Begin with Phase A (Domain Contracts).**

Rationale:
1. Lowest risk (additive changes only, no behavior change).
2. Highest foundational value (enables all subsequent phases).
3. Clear acceptance criteria (aliases, enum values, test passage).
4. No dependency on other phases.

First concrete task: Add `PENDING`, `RUNNING`, `PARTIAL`, `SKIPPED`, `FAILED`, `CANCELLED` to `Status` enum in `src/uvie/domain/enums.py`.

---

*Document 10 of 10. Specification complete. Implementation may begin with Phase A.*
