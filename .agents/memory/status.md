# Status

_Last updated: 2026-12-04. Keep this under ~60 lines. Replace stale lines; don't append a diary._

## Phase
**M0 Foundation done; local Docker deployment running (walking skeleton).** Spec in `docs/01–09`; plan in `docs/10-implementation-plan.md` (MVP = M0–M4 at $0 LLM spend). Repo: github.com/vt132/System-design-KB (`main`).

## Done
- Design docs 01–10; decision log D1–D30. All questions resolved except **Q5 (public hosting)**.
- 10 diagrams generated from `docs/diagrams/render.py`.
- Agent setup: `AGENTS.md` + adapters; shared memory; skills.
- **M0-1…M0-6:** repo + first commit; `pyproject.toml` (hatchling, extras, `kb` script); `src/` skeleton (`kbcore`, `kbserver`, `kbingest`, `kbcli`); ruff / mypy strict / pytest / import-linter config; CI without secrets; licenses; AGENTS.md commands.
- **`uv.lock`** committed-ready (81 packages, uv 0.13.12, generated in a container). CI now uses `uv sync --locked --extra server`.
- **Local deployment (M4-5 done early as a skeleton):** `Dockerfile` (multi-stage, uv, non-root, healthcheck), `compose.yaml` (read-only, no capabilities, localhost:8080), allowlist `.dockerignore`. `kb serve` + `kbserver.app` provide `/healthz`, `/version`, `/openapi.json`. Verified locally. CI job `docker` builds and smoke-tests the image.
- **M2-0 (partial):** FTS5 + `unicode61 remove_diacritics 2` works on Windows Python 3.12.
- Tests: 9 pass locally (smoke + server).

## Open / blocked
- **Q5 public hosting:** undecided; local Docker for now.
- **CI:** the first push failed on `ruff format` only (and the Dependabot PRs #1 and #2 failed for the same reason). Fixed locally; all checks pass in `scripts/ci-in-docker.sh`. The `docker` CI job is still unverified on GitHub. After pushing, ask Dependabot to rebase PRs #1 and #2 (`@dependabot rebase`).
- **CODEOWNERS:** needs the maintainer's GitHub handle (`vt132`?). Confirm before adding.
- Pin workflow actions to commit SHAs (dependabot will then keep them updated).

## Next steps (task IDs from docs/10)
1. Commit + push this change; fix anything the first CI run flags.
2. **M1-1 → M1-3** (needs the maintainer): `scope.md`, `kb/vocab/taxonomy.yaml`, facet vocab for ~5 categories.
3. **M2-1 → M2-3:** Pydantic models, vocab loader, KB loader (frontmatter via PyYAML). Then M2-6 bakes `kb.sqlite` into the image (see the Dockerfile `M2:` comment).

## In progress
- Nothing.

## Local environment note
- The maintainer's machine is low on disk: don't install Python packages locally. Use an existing env for `python -m pytest`; ruff, mypy and import-linter run in CI; uv runs only inside containers.
