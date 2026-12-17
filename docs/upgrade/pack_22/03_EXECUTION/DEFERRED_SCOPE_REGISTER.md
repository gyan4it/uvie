# UVIE 2.2 Deferred Scope Register

The source audit explicitly classifies the following as deferred, blocked, or accepted. Do not silently reopen them in this programme.

| Item | Source classification | UVIE 2.2 decision |
|---|---|---|
| JobQueue/CacheManager wiring into PDF flow | Deferred by prior spec | Evaluate only VLM cache integration; do not broaden PDF/job wiring |
| Video perception | Deferred | Remain deferred |
| Multi-client/concurrency testing | Deferred; sequential design required | Remain deferred |
| MCP/CLI staging auto-invocation | Deferred | Remain deferred except verify current inference path security |
| Project roots stored separately | Deferred | No migration |
| Automatic preprocessing from quality analysis | Deferred | Remain deferred; targeted crop preparation is in scope |
| Full-resolution VLM inference | Deferred | Remain deferred |
| Genuine scanner PDF validation | Blocked by hardware | Report blocked; do not simulate as real scan validation |
| Logo pages classified as mixed | Accepted by design | Preserve unless a separately evidenced defect appears |
| Complexity score tie-break by page order | Accepted by design | Preserve |
| Simple SSIM implementation | Accepted | Preserve; no unrelated replacement |
| Video `MODEL_NOT_CONFIGURED` | Deferred | Preserve and document |

Synthetic scanner-like fixtures may test parser robustness, but must not be reported as genuine scanner validation.
