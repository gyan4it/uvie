# UVIE 2.2.1 — Phase D15: Release Tag Conflict Investigation Report

## Executive summary

The existing `v2.2.1` tag is an annotated tag pointing to commit `355b2dce3304e502f9c67bc4c02d820054127a53`,
which represents an earlier Phase 3–6 state. It exists both locally and on the remote. The current
release candidate is built from commit `7498aa255100656e0ad2c875e3af44ddec9fbd26` and is a
continuation of that work.

Recommended strategy: **preserve the existing `v2.2.1` tag and release a new version (`2.2.2`)**.

Final verdict: **APPROVED FOR VERSIONING DECISION**.

## 1. Existing tag evidence

- Tag name: `v2.2.1`
- Tag type: annotated
- Tag object SHA: `63bd289a49c4ec59bff9926da41f620dabc9f270`
- Tag target commit: `355b2dce3304e502f9c67bc4c02d820054127a53`
- Tag message: `UVIE 2.2.1 - PASS WITH LIMITATIONS release`
- Tag date: 2026-12-22
- Target commit message: `feat: Phase 3-6 - evidence envelope, resource gate, observability, OCR cache`
- Target commit date: 2026-12-20
- Target exists locally: YES
- Target is an ancestor of the authorized release commit: YES
- Tag is on remote: YES
- Local and remote tag targets match: YES

## 2. Remote status

- Remote URL: `https://github.com/gyan4it/uvie.git`
- Remote tag `refs/tags/v2.2.1`: `63bd289a49c4ec59bff9926da41f620dabc9f270`
- Remote tag target: `355b2dce3304e502f9c67bc4c02d820054127a53`
- Remote access: SUCCESS
- The tag is already distributed on the remote.

## 3. Commit history analysis

- `v2.2.1` points to commit `355b2dce3304e502f9c67bc4c02d820054127a53`.
- The authorized release commit is `7498aa255100656e0ad2c875e3af44ddec9fbd26`.
- The authorized commit is a direct continuation: it is on the same branch and is ahead of the old
  tag by multiple commits including Phase A–C and Phase D work.
- The old tag represents an earlier project state, not the current release candidate.
- The existing `v2.2.1-phase-c-baseline` tag points to `89ca79320145059fece1d369a384d7f7c369d510`,
  which is also an ancestor of the authorized release commit.

## 4. Versioning options

### Option A — Preserve existing `v2.2.1` and release a new version (RECOMMENDED)

Example: `2.2.2`.

Benefits:
- Preserves the existing remote tag and its historical meaning.
- Avoids tag collision.
- Follows semantic versioning: a new stable release must be greater than the already published `2.2.1`.
- Keeps the current release candidate's source commit immutable.

Risks:
- Requires version metadata updates.
- Requires documentation and manifest updates.
- Requires rebuilding and re-verifying the portable artifact.
- Existing references to `2.2.1` as the final release must be updated.

Package metadata implications:
- `pyproject.toml`, `__init__.py`, tracing, FastAPI metadata, CLI fallback, documentation and
  portable package metadata must use the new version.

Artifact implications:
- The D12/D13 artifact cannot be represented as `2.2.2` without rebuilding.
- A new SHA-256 and manifest record are required.

Git history implications:
- No history rewrite is required.

### Option B — Preserve existing tag and use a prerelease identifier

Example: `v2.2.1-rc.1`.

Benefits:
- Keeps the `2.2.1` base version in the identifier.
- Avoids moving the existing stable tag.

Risks:
- Semantically confusing because the existing `v2.2.1` tag already exists as a stable release.
- A prerelease normally precedes, not follows, a stable release.
- Package metadata would need prerelease handling.
- The current artifact is a release candidate, not a stable release.

### Option C — Preserve the old tag and use another explicitly differentiated release identifier

This option is only appropriate if compatible with the project's versioning policy and distribution
tooling. Build metadata such as `2.2.1+phasec` is not a suitable disguise for a conflicting stable
release and should not be used for this purpose.

## 5. Release artifact compatibility

The existing D12/D13 artifact is associated with:
- Package version: `2.2.1`
- Source commit: `7498aa255100656e0ad2c875e3af44ddec9fbd26`
- SHA-256: `e9fd06db02249a12faf5dbb4b72f05362d711bf9c0eee36aa2d7cd47f973bbde`

If the release version changes, the following must be updated and re-verified:
- `pyproject.toml`
- package metadata
- CLI version reporting
- release documentation
- portable package metadata
- SHA-256
- release manifest

## 6. Release risk assessment

| Risk | Severity | Evidence |
|------|----------|----------|
| Tag collision | CRITICAL | `v2.2.1` exists on local and remote and points to `355b2dce3304e502f9c67bc4c02d820054127a53` |
| Remote distribution risk | HIGH | Remote tag target matches local tag target |
| Version identity conflict | HIGH | Current source and artifact use `2.2.1` while published tag represents an earlier state |
| Artifact naming conflict | MEDIUM | Current artifact is named `uvie-2.2.1-windows-portable.zip` |
| Existing user compatibility | MEDIUM | Users may already reference the existing `v2.2.1` tag |
| Release documentation inconsistency | MEDIUM | Documentation and manifest identify the current release as `2.2.1` |

## 7. Recommendation

Recommended strategy: **Option A — preserve the existing `v2.2.1` tag and release a new version.**

Use `2.2.2` for the final release. The existing `v2.2.1` tag remains historically valid and points
to its original commit. The current release candidate then becomes a new patch release rather than
conflicting with an already distributed tag.

Required authorization before implementation:
- Approve changing the release version from `2.2.1` to `2.2.2`.
- Approve updating package metadata, documentation, manifest and portable artifact naming.
- Approve rebuilding and re-verifying the portable artifact.
- Approve creating a new tag only after the committed source snapshot and artifact are final.

What should remain unchanged:
- Existing `v2.2.1` tag.
- Existing Git history.
- Phase C baseline tag.
- Current release candidate until a new version is explicitly authorized.

## 8. Explicit authorization requirements

No action may be taken without explicit authorization for:
- Version metadata changes.
- New artifact build.
- Tag creation.
- Tag movement or deletion.
- Remote push.
- Publication or deployment.

## 9. Final verdict

**APPROVED FOR VERSIONING DECISION**

The investigation is complete. The existing `v2.2.1` tag is confirmed on both local and remote
repositories and represents an earlier state. The recommended resolution is to preserve it and
release a new version (`2.2.2`). No tags, commits, pushes, builds, or version changes were performed.