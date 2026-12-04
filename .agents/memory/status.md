# Status

_Last updated: 2026-12-04. Keep this under ~60 lines. Replace stale lines; don't append a diary._

## Phase
**M0 done; M1 done** (scope, taxonomy, facets, 13 cards and all 30 concepts approved, `reviewed: true`; `reconciliation` and `log-compaction` are approved `grounded: false` exceptions). Next: M2 `kbcore`. Local Docker skeleton running. Spec in `docs/01–09`; plan in `docs/10-implementation-plan.md` (MVP = M0–M4 at $0 LLM spend). Repo: github.com/vt132/System-design-KB (`main`).

## Done
- Dependabot PRs #1 (checkout v7) and #2 (setup-uv v7) merged.
- **Repo hygiene:** M1 pushed to `main`, CI fully green (check + docker). CODEOWNERS (@vt132). `main` protected: requires `check` + `docker` checks and 1 code-owner approval; stale reviews dismissed; linear history; no force-push or deletion; admins not enforced (the maintainer can bypass). **Agents and other contributors must open PRs** instead of pushing to `main`.
- Design docs 01–10; decision log D1–D30. All questions resolved except **Q5 (public hosting)**.
- 10 diagrams generated from `docs/diagrams/render.py`.
- Agent setup: `AGENTS.md` + adapters; shared memory; skills.
- **M0-1…M0-6:** repo + first commit; `pyproject.toml` (hatchling, extras, `kb` script); `src/` skeleton (`kbcore`, `kbserver`, `kbingest`, `kbcli`); ruff / mypy strict / pytest / import-linter config; CI without secrets; licenses; AGENTS.md commands.
- **`uv.lock`** committed-ready (81 packages, uv 0.13.12, generated in a container). CI now uses `uv sync --locked --extra server`.
- **Local deployment (M4-5 done early as a skeleton):** `Dockerfile` (multi-stage, uv, non-root, healthcheck), `compose.yaml` (read-only, no capabilities, localhost:8080), allowlist `.dockerignore`. `kb serve` + `kbserver.app` provide `/healthz`, `/version`, `/openapi.json`. Verified locally. CI job `docker` builds and smoke-tests the image.
- **M2-0 (partial):** FTS5 + `unicode61 remove_diacritics 2` works on Windows Python 3.12.
- Tests: 9 pass locally (smoke + server); `scripts/ci-in-docker.sh` passes every CI check.
- **M1 (draft, `reviewed: false`):** `scope.md`; `kb/vocab/taxonomy.yaml`; facet vocab (`_shared`, `data`, `messaging`, `payment`); `kb/vocab/proposed.yaml`; 27 concept stubs + 3 concept cards (event-driven, outbox, idempotency); 10 component cards (postgres, mysql, redis, valkey, kafka, redpanda, rabbitmq, nats, stripe, sepay); `evals/queries.yaml` (33 queries, 10 holdout). Prototype validator passes; 172/188 source URLs confirmed (mysql.com blocks automated checks).

## Open / blocked
- **Local `main` rewritten, not pushed:** the Claude co-author trailers were removed from the 2 M1 commits (contents identical). Publishing needs a force-push by the maintainer; the old history is in branch `backup/main-before-trailer-rewrite`.
- `gh` is installed and logged in (vt132). In Git Bash call it as `"/c/Program Files/GitHub CLI/gh.exe"` until the shell PATH picks it up.
- **Q5 public hosting:** undecided; local Docker for now.
- Pin workflow actions to commit SHAs (dependabot will then keep them updated).

## Next steps (task IDs from docs/10)
1. **M2-1 → M2-3:** Pydantic models, vocab loader, KB loader (frontmatter via PyYAML). Port the prototype checks (`docs/02` §2.8) into `kbcore/validate`. Cards also use `status.released` and `status.latest_lts`, so add them to the model. Then M2-6 bakes `kb.sqlite` into the image (see the Dockerfile `M2:` comment).

## In progress
- Nothing.

## Local environment note
- The maintainer's machine is low on disk: don't install Python packages locally. Use an existing env for `python -m pytest`; ruff, mypy and import-linter run in CI; uv runs only inside containers.
