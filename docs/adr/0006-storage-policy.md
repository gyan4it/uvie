# ADR-0006: Storage policy

## Status

Proposed

## Decision

Temporary media and derived files live in a private temp directory with configurable retention (`temp_retention_minutes`, default 30). Cleanup runs after successful and failed requests. Storage is internal (`storage_ref`), never an unrestricted public path. No model weights, datasets, private media, secrets or temp outputs are tracked in Git.

## Rationale

FR-022 (safe cleanup) and NFR-007 (privacy) require bounded temp-file lifecycle and no raw media in logs. Governance §1 lists temp/, models/, datasets/raw/ in `.gitignore`.

## Consequences

- `Storage` port manages temp file creation and cleanup.
- Retention is configurable via YAML/env.
- Temp storage is private to the invoking user; cleaned after success and failure.
