# Status

_Last updated: 2026-12-04. Keep this under ~60 lines. Replace stale lines; don't append a diary._

## Phase
**M0–M3 done; M4 (serving) done except M4-6 deploy (blocked on Q5).** The KB is usable by agents locally over MCP (HTTP and stdio) and REST. Next: the maintainer checks Claude Code + one other MCP client (M4 exit), then Q5 → M4-6/M4-7, or start M5.

## Done
- **M4 (branch `feat/m4-serving`, not pushed):**
  - mcp 2.3.0 spike (`learnings.md`);
  - `kbserver`: 7 MCP tools + `kb://{+path}` resource, REST `/api/v1` + OpenAPI, `/raw`, `/llms.txt`, ETag = build id, bearer keys (`kb keygen`), per-client rate limit, JSON demand log, `{notice, result}` framing;
  - `kb serve --stdio`;
  - index schema v3 (`pages` table), so the server needs only `kb.sqlite`;
  - env settings (`.env.example`); `KB_BUILD_ID` renamed to `KB_REVISION`;
  - CI smoke test calls REST and MCP;
  - README quick start for connecting agents;
  - 96 tests; all CI checks pass in Docker; the hardened image was tested locally (HTTP + stdio).
- **M3:** `kbcore.query` (7 functions), `kb eval` + D26 gate vs `evals/baseline.json` (Recall@5 100, MRR 0.94).
- **M2:** models, vocab, loader, validator, SQLite/FTS5 index, generators, `kb validate` / `kb build`.
- **M1:** scope, taxonomy, facet vocab, 30 concepts (all grounded or approved exceptions), 10 component + 3 concept cards, 33 golden queries; all `reviewed: true`.
- **M0:** uv project, ruff / mypy strict / pytest / import-linter, CI without secrets, licences, CODEOWNERS.
- **Test guardrail** in `AGENTS.md`: no coverage-only tests.
- **Repo:** `main` is protected (checks `check` + `docker`, 1 code-owner approval, linear history). Agents work on branches and commit; the maintainer pushes and merges.

## Open / blocked
- **Q5 public hosting:** undecided → blocks M4-6 (deploy workflow) and the hosted part of M4-7. Deploying needs `KB_API_KEYS` and the public host in `KB_ALLOWED_HOSTS`.
- **Self-sustaining cut:** the maintainer asked when the system becomes self-sustaining (answer: M7, plus parts of M8). A proposal to move watchers and the link monitor earlier is not written yet; it needs the maintainer's go-ahead.
- `gh` is installed and logged in (vt132). In Git Bash call it as `"/c/Program Files/GitHub CLI/gh.exe"`.
- Pin workflow actions to commit SHAs.

## Next steps (task IDs from docs/10)
1. Maintainer: review/push `feat/m4-serving`, open the PR; connect Claude Code (README "Connect an AI agent") as the M4 exit check.
2. Decide Q5 → M4-6 deploy workflow → M4-7 hosted quick start.
3. M5 (ingestion without LLM, $0) can start in parallel.
4. Grow golden queries toward ~50 (scenario queries are weakest: MRR 0.71).

## In progress
- Nothing.

## Local environment note
- The maintainer's machine is low on disk: don't install Python packages locally. Use ml-env for `python -m pytest` (core tests only; server tests need the extra); ruff, mypy, import-linter and server tests run via `sh scripts/ci-in-docker.sh`.
