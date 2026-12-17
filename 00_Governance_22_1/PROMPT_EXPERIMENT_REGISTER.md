# Prompt Experiment Register

Keep the current prompt unchanged as baseline. Change one variable at a time; use identical assets/options; pre-register a small experiment set; score factual precision and unsupported assertions, not verbosity. Stop prompt experiments if Phase 1 finds a payload/transport/parser defect.

Suggested bounded set:
- P-01 current prompt baseline;
- P-02 concise single-task prompt;
- P-03 structured JSON for one narrow task;
- P-04 concise plain text for same task;
- P-05 supported crop/tile versus full image.

For each: ID, hypothesis, prompt version/hash, changed variable, asset IDs, model digest/options, runs, outcomes, accepted/rejected claims, TP/FP/FN, median/p95 latency, decision and evidence path.
