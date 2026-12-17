# Technical Audit Specification

Trace one correlated request through Decode → Prepare → Encode → Prompt → Ollama → Raw response → VIRL → ClaimExtractor → EvidenceFusion.

Inspect image orientation, dimensions, colour mode, resizing, cropping, tiling, base64/payload attachment, prompt length, model options, context/token limits, timeout, streaming and chunk aggregation, response envelope extraction, truncation, retries, cancellation, exceptions, status mapping, parser input and fusion conversion.

Capture safe metadata only: request ID, asset ID, dimensions, format, encoded byte count, prompt version/length, model/digest/options, timeout, stream mode, HTTP status, response length, finish reason, elapsed time, outcome and claim counts. Redact secrets and private document content; cap diagnostic sizes.

Deliver `reports/uvie_2_2_1/inference_path_audit.md` with code references, sanitized evidence, confirmed causes, unconfirmed hypotheses and minimal fixes. Do not blame model capability until correct image delivery and complete response extraction are verified.
