# C1.5 — Remaining Limitations

Status: **PASS WITH LIMITATIONS**.

## 1. REST PDF parity is intentionally absent

No REST PDF endpoint was added. C1.5 only extracts the MCP PDF handler into a service and shares the
instance through `app.state.tool_registry`; REST clients still cannot invoke PDF analysis over HTTP.

## 2. Crash-safe temporary cleanup is not claimed

Normal exceptions, invalid input, resource-limit failure and cancellation are handled by context
managers. A process crash, power loss or `os._exit` can leave temporary files. A startup cleanup
mechanism would require a broader reliability architecture change and is not authorized in C1.5.

## 3. PDF per-page perception payload is unchanged

The v2.0 perception payload returned inside each PDF page remains byte-compatible and carries no
PDF-specific provenance. PDF provenance is additive at document and page level only. This preserves
the C1.1 cross-run parity contract.

## 4. Native text identity depends on extraction stability

Native text evidence identities are derived from source hash, page number and span index. If the
underlying extraction order changes, identities change accordingly. No content-independent stable
identity is claimed.

## 5. OCR evidence is only created when OCR runs

OCR evidence records are generated only when OCR text blocks are present. The service does not fabricate
OCR evidence for failed or empty OCR calls. Per-page OCR failures are reported in `page.errors`.

## 6. Provenance remains per-call

There is no provenance database or cross-request chain. PDF source and page identities are stable only
for the same source content and available source hash.

## 7. Memory controls are conservative but not hardware-specific

- File size defaults to 500 MB.
- Raster pixel defaults to 40,000,000 pixels.
- RAM gate remains 1000 MB.
- Large scanned documents at high DPI can still require significant memory; the measured run used
  small synthetic pages and `raster_dpi=36`.
- No parallel page processing or multi-worker rendering is implemented.

## 8. PDF-specific orchestration tests are minimal

C1.5 adds 35 unit tests and 12 integration tests. C1.6 should add end-to-end perception, PDF
regression and MCP/REST parity tests for the final release gate.

## 9. Explicitly out of scope

- Typed fusion output migration.
- Spatial, semantic and temporal conflict detection.
- JobQueue reliability redesign.
- Temp-file crash recovery.
- Database schema changes.
- New PDF REST endpoints.
- C1.6 implementation.
- General application architecture rewrites.

## 10. STOP condition

C1.5 is complete. C1.6 has not been started. Wait for explicit user authorization.
