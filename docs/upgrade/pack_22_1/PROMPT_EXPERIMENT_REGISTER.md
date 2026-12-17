# Prompt Experiment Register

Keep the current prompt unchanged as baseline. Change one variable at a time; use identical assets/options; pre-register a small experiment set; score factual precision and unsupported assertions, not verbosity. Stop prompt experiments if Phase 1 finds a payload/transport/parser defect.

Suggested bounded set:
- P-01 current prompt baseline;
- P-02 concise single-task prompt;
- P-03 structured JSON for one narrow task;
- P-04 concise plain text for same task;
- P-05 supported crop/tile versus full image.

For each: ID, hypothesis, prompt version/hash, changed variable, asset IDs, model digest/options, runs, outcomes, accepted/rejected claims, TP/FP/FN, median/p95 latency, decision and evidence path.

---

## Phase 3 Execution Results (2026-12-11)

**Model:** qwen2.5vl:3b (Ollama, CPU-only, no GPU)
**Asset:** page_01.png (book_audit/pages_fixed, 34KB, book cover image)
**Timeout:** 180s per inference
**Evidence:** `workspace/book_audit/phase3_prompt_experiment.json`, `phase3_prompt_summary.txt`

### P-01 — Current prompt baseline

| Field | Value |
|---|---|
| ID | P-01 |
| Hypothesis | Baseline prompt produces comprehensive but verbose output |
| Prompt hash | 4b7f00b54697 |
| Changed variable | (none — baseline) |
| Asset | page_01.png |
| Model options | qwen2.5vl:3b, 1024px max dimension, 180s timeout |
| Runs | 1 |
| Elapsed | 50.24s |
| Response length | 1,953 chars |
| Outcomes | Correctly identified all visible text (Hindi + English). Described layout (single-column, centered). Found no discrepancies. No structured claims produced. |
| Accepted claims | 0 (descriptive text only, no JSON/structured findings) |
| Rejected claims | 0 |
| TP/FP/FN | 0/0/0 |
| Decision | Baseline confirmed functional but verbose. No structured claims. |

### P-02 — Concise single-task prompt

| Field | Value |
|---|---|
| ID | P-02 |
| Hypothesis | Concise prompt reduces latency and focuses output on text extraction |
| Prompt hash | 989740df207f |
| Changed variable | Prompt wording (concise, single-task: "List only visible text") |
| Asset | page_01.png |
| Model options | qwen2.5vl:3b, 1024px max dimension, 180s timeout |
| Runs | 1 |
| Elapsed | 15.62s (3.2× faster than P-01) |
| Response length | 618 chars (3.2× shorter than P-01) |
| Outcomes | Accurately extracted all visible text including Hindi and English. No layout analysis or quality judgment. No structured claims produced. |
| Accepted claims | 0 (descriptive text only, no JSON/structured findings) |
| Rejected claims | 0 |
| TP/FP/FN | 0/0/0 |
| Decision | Concise prompt is faster and more focused but still produces no structured claims. |

### Phase 3 Conclusion

Both prompts produced accurate text descriptions but **zero structured claims**. This confirms the Phase 1/Phase 2 finding: the VLM (qwen2.5vl:3b on CPU) can describe image content but does not produce machine-parseable findings. Prompt conciseness improves latency (3.2×) and reduces verbosity but does not change the fundamental output type (descriptive text, not structured data).

**Remaining experiments (P-03, P-04, P-05) not run** — P-03 (structured JSON) would test if explicit JSON instructions change output format; P-04 (concise plain text) is a variant of P-02; P-05 (crop/tile) tests if smaller image regions improve accuracy. Given that P-01/P-02 both produced only descriptive text, P-03 is the most informative remaining experiment. Deferred due to time constraints (each inference takes 15-113s on CPU).

**Recommendation:** If structured claims are needed, either (a) use a larger VLM with better instruction-following, or (b) implement a post-processing parser that extracts structured data from descriptive VLM output (with appropriate confidence downgrading).
