# UVIE 2.2.1 Release Acceptance

Mandatory gates:
1. Current repository, runtime and model identity verified.
2. Actual image payload and response handling audited.
3. Labelled authorized benchmark and prompt/model identity recorded.
4. Empty, timeout, transport, model and schema failures distinguished.
5. Actual model responses tested through ClaimExtractor.
6. At least one real model claim reaches EvidenceFusion for positive integration. If none, mark NOT DEMONSTRATED and do not claim full semantic integration.
7. VLM-only claims remain unverified.
8. Deterministic PDF/OCR/OpenCV behavior preserved.
9. UVIE, Ollama and system resources measured separately.
10. Tests/lint/type checks reported with commands and actual results.
11. No cloud API, model download, secret, unsafe concurrency or out-of-scope feature.
12. Tracker, risk register, decision log and final report complete.

Decision:
- PASS: all gates met and defined semantic tasks demonstrated.
- PASS WITH LIMITATIONS: safety, deterministic regression and operational gates pass; capability limits explicit.
- NOT READY: safety, provenance, regression or diagnostic gates fail, or evidence is insufficient.

Never claim broad “reliable AI vision”; specify tested categories, assets, sample sizes and outcomes.
