# Status

_Last updated: 2026-12-04. Keep this under ~60 lines. Replace stale lines; don't append a diary._

## Phase
**M0, M1 and M2 done.** `kbcore` validates and indexes the KB (`kb validate`, `kb build`); the image bakes the index in. Next: **M3** query layer + retrieval evals.

## Done
- **M2 (staged, not committed):** `kbcore` models, vocab and KB loaders, validator (02 §2.8–2.9, serve-safe, evals), SQLite index + FTS5, `_index.md` + `llms.txt` generators, `kb validate` / `kb build`, 62 tests; Docker bakes `/opt/kb/kb.sqlite`; CI runs validate + build.
- Claude co-author trailers removed from history (force-pushed by the maintainer).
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
- `gh` is installed and logged in (vt132). In Git Bash call it as `"/c/Program Files/GitHub CLI/gh.exe"` until the shell PATH picks it up.
- **Q5 public hosting:** undecided; local Docker for now.
- Pin workflow actions to commit SHAs (dependabot will then keep them updated).

## Next steps (task IDs from docs/10)
1. **M3-1 → M3-7:** `kbcore.query` (tree, tag, search, get, compare, match, related) over `kb.sqlite`, results carrying level/reviewed/as_of/build id; `kb eval` (Recall@5, MRR, nDCG) with the D26 CI gate.

## In progress
- Nothing.

## Local environment note
- The maintainer's machine is low on disk: don't install Python packages locally. Use an existing env for `python -m pytest`; ruff, mypy and import-linter run in CI; uv runs only inside containers.
