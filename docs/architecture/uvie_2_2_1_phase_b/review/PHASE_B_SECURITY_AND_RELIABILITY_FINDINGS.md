# Phase B Security and Reliability Findings

**Document:** UVIE 2.2.1 Phase B — Independent Architecture Review  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## 1. CacheManager path traversal (FINDING-CACHE-01)

**Severity:** LOW (not exploitable in production)

**Evidence:**
- `cache.py:23`: `_path(self, key)` returns `self.cache_dir / f"{key}.json"`.
- `cache.py:19`: `fingerprint(*parts)` returns `hashlib.sha256(...).hexdigest()` (64 hex chars).
- In production, `key` always comes from `fingerprint()`. No attacker-controlled path.
- Risk exists only if `get(key)` or `put(key, value)` is called with attacker-controlled key directly.

**Impact:** Theoretical path traversal if cache API is exposed to untrusted input.

**Recommended fix:** Sanitize key in `_path()`: validate `re.fullmatch(r"[a-f0-9]{64}", key)` or use `os.path.basename()`. Add regression test.

**Classification:** Defensive hardening, not a vulnerability. Not a Phase B requirement.

---

## 2. Untrusted model output (FINDING-VLM-01)

**Severity:** MEDIUM

**Evidence:**
- `ollama_adapter.py:120-134`: `analyze_image()` parses JSON response and extracts `response` field.
- `virl.py:130-164`: `ClaimExtractor.extract()` parses raw text as JSON. If parsing fails, entire text becomes one claim.
- `_sanitize_for_prompt()` exists in `visual_reasoning_service.py:42-58` but is only used in the visual reasoning path, not in the MCP unified pipeline.

**Impact:** Prompt injection via image text or OCR content could influence VLM output. VLM output is parsed as JSON and stored as claims.

**Mitigation:** Schema validation via `ModelOutput` (extra="ignore"). VLM claims are always `model_inferred` (never verified). VIRL classifies responses but does not verify semantics.

**Recommended fix:** Ensure `_sanitize_for_prompt()` is called on all text before VLM prompt construction. Already exists in visual reasoning service. MCP unified pipeline should also sanitize.

**Classification:** MEDIUM. Address in Phase C (orchestration) or Phase E (security).

---

## 3. File path validation (FINDING-PATH-01)

**Severity:** LOW (well-implemented)

**Evidence:**
- `path_validator.py:20`: `resolve_allowed_path()` implements default-deny with allowed roots.
- `tools.py:441, 1239`: All MCP handlers call `resolve_allowed_path()` before processing.
- `routes.py:36`: REST routes call `resolve_allowed_path()`.
- `allow_remote_urls: false` by default.

**Impact:** No path traversal possible. Default-deny is correct.

**Recommended fix:** None. Already well-implemented.

---

## 4. Temporary file cleanup (FINDING-TEMP-01)

**Severity:** LOW (crash recovery gap)

**Evidence:**
- `tools.py:1530`: `finally` block cleans up temp files.
- No `atexit` handler. No startup sweep.
- If process crashes (SIGKILL), rasters persist in `tempfile.gettempdir()/uvie_pdf_pages/`.

**Impact:** Disk space leak on crash. Stale rasters accumulate.

**Recommended fix:** Add startup sweep of `uvie_pdf_pages/` directory. Use `tempfile.TemporaryDirectory()` context manager. Already documented in Phase A (DEF-008).

**Classification:** LOW. Address in Phase E (reliability).

---

## 5. Serialization of untrusted data (FINDING-SER-01)

**Severity:** LOW

**Evidence:**
- `cache.py:36`: `json.dumps(value, default=str)` uses `default=str` which safely stringifies non-serializable values.
- `tools.py:69`: `json.dumps(result, ensure_ascii=False, default=str)` in MCP response serialization.
- Pydantic models use `extra="ignore"` (EvidenceEnvelope, ModelOutput).

**Impact:** No injection risk. `default=str` is safe.

**Recommended fix:** None. Already safe.

---

## 6. Resource constraints (8 GB RAM, CPU-only)

**Assessment:** The proposed Phase B architecture is appropriate for the target hardware.

- Evidence records are frozen dataclasses (immutable, cacheable, minimal memory).
- Provenance is a frozen dataclass (7-12 fields, ~200 bytes per record).
- Evidence relationships are frozen dataclasses (minimal).
- Validation is lightweight (field checks only, no heavy computation).
- No heavyweight dependencies proposed (stdlib + existing pydantic).
- Sequential execution by default (single VLM worker).
- No concurrent inference (CPU cannot handle it).

**No resource concerns.**

---

## 7. JobQueue reliability (FINDING-JOB-01)

**Severity:** MEDIUM (reliability, not security)

**Evidence:**
- `job_queue.py:126-128`: Retries append to `failed_pages`/`errors` without removing stale entries. Duplicate failure records on retry.
- `job_queue.py:89-90`: `cancel()` is in-memory only. Cancellation state lost on restart.
- `job_queue.py:69-71`: `max_workers` is accepted but ignored (always sequential).
- `job_queue.py:138-139`: `resume()` is just an alias for `run()`.

**Impact:** Retry can flip a later-successful run to "failed" (stale failure records). Cancel doesn't persist. max_workers config is misleading.

**Classification:** MEDIUM reliability. Belongs in a separately scoped reliability phase, NOT Phase B.

**Recommendation:** Move JobQueue fixes to Phase E (reliability) or a dedicated reliability phase. Do not include in Phase B.

---

## 8. Summary

| Finding | Severity | Phase | Action |
|---|---|---|---|
| FINDING-CACHE-01 | LOW | Defensive fix | Sanitize cache key (not a Phase B requirement) |
| FINDING-VLM-01 | MEDIUM | Phase C/E | Ensure prompt sanitization in all paths |
| FINDING-PATH-01 | LOW | None | Already well-implemented |
| FINDING-TEMP-01 | LOW | Phase E | Add startup sweep |
| FINDING-SER-01 | LOW | None | Already safe |
| FINDING-JOB-01 | MEDIUM | Separate reliability phase | Fix JobQueue bugs |

**No security blockers for Phase B.** All findings are LOW or MEDIUM, and none block the Phase B evidence/provenance work.

---

*Document: PHASE_B_SECURITY_AND_RELIABILITY_FINDINGS.md*
