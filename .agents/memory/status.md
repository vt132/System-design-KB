# Status

_Last updated: 2026-12-07. Keep this under ~60 lines. Replace stale lines; don't append a diary._

## Phase
**M0–M4 done (M4-6 deploy blocked on Q5). M5 (ingestion, $0) code done on branch `feat/m5-ingestion`; live run done for 3 of 4 sources.** Next: Wikidata + GitHub harvest (needs `KB_INGEST_CONTACT` and `GITHUB_TOKEN` from the maintainer), then M6 (LLM triage, needs budget approval).

## Done
- **M5 (branch `feat/m5-ingestion`, not pushed):**
  - state DB + migrations;
  - polite fetcher (ETag, per-host spacing, robots.txt, retries, size cap, generic UA);
  - L1 sanitizer;
  - harvesters: CNCF, awesome-selfhosted, Wikidata (QIDs checked live), GitHub GraphQL, anchor catalogs;
  - dedupe + importance score; `kb ingest harvest|score|report` + catalog grounding-gap report;
  - 126 tests; all CI checks pass in Docker;
  - live: 2,764 candidates from CNCF + awesome-selfhosted, 9 catalogs harvested (report in `.cache/ingest/`, not committed).
- **M4 (merged, PR #3):** MCP (HTTP + stdio) + REST + raw pages, API keys, rate limit, ETag, demand log.
- **M3:** `kbcore.query` (7 functions), `kb eval` + D26 gate vs `evals/baseline.json` (Recall@5 100, MRR 0.94).
- **M2:** models, vocab, loader, validator, SQLite/FTS5 index, generators, `kb validate` / `kb build`.
- **M1:** scope, taxonomy, facet vocab, 30 concepts (all grounded or approved exceptions), 10 component + 3 concept cards, 33 golden queries; all `reviewed: true`.
- **M0:** uv project, ruff / mypy strict / pytest / import-linter, CI without secrets, licences, CODEOWNERS.
- **Test guardrail** in `AGENTS.md`: no coverage-only tests.
- **Repo:** `main` is protected (checks `check` + `docker`, 1 code-owner approval, linear history). Agents work on branches and commit; the maintainer pushes and merges.

## Open / blocked
- **M5 live run:** Wikidata needs `KB_INGEST_CONTACT` (contact URL or email for the User-Agent); GitHub needs `GITHUB_TOKEN`. Maintainer to provide or run them.
- **Catalog config (vocab, maintainer):** `awesome-system-design` README is 404; `distsys-for-fun-and-profit`, `google-sre-books` and `awesome-scalability` index pages aren't item lists, so `harvest: manual` may fit better.
- **Q5 public hosting:** undecided → blocks M4-6 (deploy workflow) and the hosted part of M4-7. Deploying needs `KB_API_KEYS` and the public host in `KB_ALLOWED_HOSTS`.
- **Self-sustaining cut:** the maintainer asked when the system becomes self-sustaining (answer: M7, plus parts of M8). A proposal to move watchers and the link monitor earlier is not written yet; it needs the maintainer's go-ahead.
- `gh` is installed and logged in (vt132). In Git Bash call it as `"/c/Program Files/GitHub CLI/gh.exe"`.
- Pin workflow actions to commit SHAs.

## Next steps (task IDs from docs/10)
1. Maintainer: review/push `feat/m5-ingestion`; provide `KB_INGEST_CONTACT` + `GITHUB_TOKEN` (or run `kb ingest harvest wikidata github` locally) to finish M5-6.
2. Maintainer: connect Claude Code to the KB (M4 exit check); decide Q5 → M4-6/M4-7.
3. M6 (LLM workers) needs budget approval and the M6-0 Gemini spike.
4. Grow golden queries toward ~50 (scenario queries are weakest: MRR 0.71).

## In progress
- Nothing.

## Local environment note
- The maintainer's machine is low on disk: don't install Python packages locally. Use ml-env for `python -m pytest` (core tests only; server tests need the extra); ruff, mypy, import-linter and server tests run via `sh scripts/ci-in-docker.sh`.
