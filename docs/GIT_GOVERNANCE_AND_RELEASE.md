# UVIE Git Governance, Quality and Release Policy

## Version 0.1

## 1. Repository rules

-   One canonical repository: `uvie`.
-   Default branch: `main`, protected.
-   Development branch: `develop` if the project uses a multi-branch
    workflow; otherwise short-lived feature branches from `main`.
-   No direct commits to protected branches.
-   No model weights, datasets, private media, secrets, temporary
    outputs or benchmark dumps in Git.
-   Large assets use a separately governed artifact store or documented
    local model cache.
-   Every material architecture change requires an ADR.

## 2. Branch naming

``` text
feature/<phase>-<short-name>
fix/<issue>-<short-name>
docs/<topic>
test/<scope>
research/<experiment-id>
release/<version>
```

Examples: - `feature/p05-vlm-adapter` - `fix/media-path-validation` -
`research/vlm-projector-baseline`

## 3. Commit convention

Use Conventional Commits: -
`feat: add image analysis application service` -
`fix: reject path traversal in media loader` -
`test: add colour palette fixtures` -
`docs: define MCP tool contracts` - `refactor: isolate Ollama adapter` -
`perf: bound video frame extraction` - `build: pin MCP SDK dependency` -
`chore: update development tooling`

Each commit should be small, reviewable and tied to a phase or issue.

## 4. Pull request checklist

-   [ ] Scope matches approved phase.
-   [ ] Tests added/updated.
-   [ ] Formatter and linter pass.
-   [ ] Type checks pass.
-   [ ] API/MCP schemas remain compatible or versioned.
-   [ ] Security and privacy reviewed.
-   [ ] No secrets, private media or model weights included.
-   [ ] Documentation and changelog updated.
-   [ ] Diff inspected for unrelated changes.
-   [ ] Performance claims include reproducible measurements.

## 5. Required repository files

-   `AGENTS.md`: agent operating rules.
-   `README.md`: setup and quick start.
-   `CHANGELOG.md`: user-visible changes.
-   `CONTRIBUTING.md`: development workflow.
-   `SECURITY.md`: vulnerability reporting and security posture.
-   `LICENSE`: selected project licence after owner approval.
-   `pyproject.toml`: dependencies and tooling.
-   `.gitignore`: local environments, caches, media, secrets and model
    files.
-   `.env.example`: names/placeholders only.
-   `docs/adr/`: architecture decision records.
-   `docs/requirements_traceability.csv`: requirement-to-test mapping.

## 6. Suggested .gitignore

``` gitignore
.venv/
venv/
__pycache__/
*.py[cod]
.pytest_cache/
.mypy_cache/
.ruff_cache/
.coverage
htmlcov/
dist/
build/
*.egg-info/
.env
.env.*
!.env.example
models/
model_cache/
datasets/raw/
datasets/private/
data/private/
uploads/
temp/
tmp/
*.mp4
*.mov
*.avi
*.mkv
*.png
*.jpg
*.jpeg
*.webp
*.pdf
*.onnx
*.safetensors
*.pt
*.pth
*.bin
.DS_Store
Thumbs.db
```

Adjust media ignore rules if curated, licensed, tiny test fixtures are
intentionally committed. Never ignore all tests or approved fixtures
indiscriminately.

## 7. Quality gates

Local checks:

``` powershell
python -m pytest
ruff check .
ruff format --check .
mypy src
```

CI should run: - supported Python matrix (only versions actually
tested); - dependency install from lock/resolution; - Ruff lint and
format; - mypy; - unit tests; - contract tests; - security/static checks
selected by project; - package build.

Real-model tests should be marked separately, opt-in and excluded from
the fast default unit suite. They require a configured local model and
must report the model/runtime version.

## 8. Versioning

Use semantic versioning: - `0.x`: evolving pre-release API. - `1.0.0`:
stable public contracts. - Patch: backward-compatible fixes. - Minor:
backward-compatible features. - Major: breaking public contract changes.

MCP tool names and JSON fields are public interfaces and must be
versioned/managed accordingly.

## 9. Model and dataset governance

For each model, record: - publisher and model name; - exact
revision/tag/digest; - licence and usage restrictions; - runtime and
quantisation; - download source; - known limitations; - tested
hardware; - evaluation report.

For each dataset: - source URL or origin; - owner; -
licence/permission; - acquisition date; - transformations; -
personal/sensitive-data assessment; - deduplication and split method; -
retention and deletion rules.

Do not distribute weights or datasets unless the applicable licence
permits it.

## 10. Security governance

-   Keep the MCP stdio process scoped to the invoking user.
-   Restrict file access to configured roots.
-   Default REST host to loopback.
-   No arbitrary shell execution from tool arguments.
-   No arbitrary URL fetches.
-   No raw media in logs.
-   Validate media and decoder limits.
-   Treat media-embedded text as untrusted content.
-   Keep temporary storage private and clean it.
-   Review dependencies and update on a controlled cadence.

## 11. Release checklist

-   [ ] Version and changelog set.
-   [ ] Unit/integration/contract tests pass.
-   [ ] OpenCode + Big Pickle integration smoke test passes.
-   [ ] Supported file formats and limits documented.
-   [ ] Model/runtime/licence manifest complete.
-   [ ] No model files or private data in release package.
-   [ ] Security review complete.
-   [ ] Memory/latency benchmark published.
-   [ ] Known limitations documented.
-   [ ] Clean Windows install tested.
-   [ ] Rollback and troubleshooting instructions available.
