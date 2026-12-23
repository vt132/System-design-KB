# Status

_Last updated: 2026-12-23. Keep this under ~60 lines. Replace stale lines; don't append a diary._

## Phase
**M0–M5 done (M4-6 deploy blocked on Q5). M6-0 to M6-4 built and merged (PR #5). D32 approved ($9/month, enforced in code; bootstrap split).** LLM setup verified live by the maintainer (`kb ingest llm-check`, $0.000239 spent). M6-3 (triage worker) built and tested offline; dry run on 200 real candidates: ~$0.18. L1 tuned (12 flags → 0). First real batch ($0.13) → 132 drafts, 22 quarantined, 1 rejected after the quarantine review and fixes (2026-12-23). Quarantine reviewed by an agent at the maintainer's request: 16 stubs added (checked against their sources by an agent, 11 corrected, then set to `reviewed: true` at the maintainer's request, 2026-12-23), 7 held (Cosmos, Fusio, Numa, PageIndex, Pi-hole, SearXNG, Serviette). The maintainer accepted the new eval baseline (Recall@5 96.97: holdout query q-sc-bg-jobs went from rank 5 to 6). Licence-file check built (`kb ingest licences`): 112 drafts with a verified or safely omitted licence, counted before the PR #5 fixes, so expect fewer. Next: maintainer refreshes the licences and reviews drafts, then proposes them with `kb ingest pr`.

## Done
- **M6-0 to M6-2 (merged, PR #5):**
  - spike → D32 (approved): Gemini paid key via the AI Pro credit, lowest tier `gemini-3.5-flash-lite`, Batch API, $9/month ceiling in code;
  - token ledger (reserve/settle, hard stop, default $0);
  - live price guard (`kb ingest prices`, 1-hour freshness);
  - `LLMClient` with Gemini and fake backends;
  - versioned triage prompt + `TriageOutput` schema;
  - CI installs the `[ingest]` extra.
- **M5 (merged, PR #4):**
  - state DB + migrations;
  - polite fetcher (ETag, per-host spacing, robots.txt, retries, size cap, generic UA);
  - L1 sanitizer;
  - harvesters: CNCF, awesome-selfhosted, Wikidata (QIDs checked live), GitHub GraphQL, anchor catalogs;
  - dedupe + importance score; `kb ingest harvest|score|report` + catalog grounding-gap report;
  - 126 tests; all CI checks pass in Docker;
  - live run, all 4 sources: 4,036 candidates (245 from ≥ 2 sources), all 10 KB components recognised, all 10 auto catalogs harvested (report in `.cache/ingest/report.md`, not committed). Wikidata: `KB_INGEST_CONTACT` = repo URL; GitHub: `GITHUB_TOKEN` from `gh auth token`.
- **M4 (merged, PR #3):** MCP (HTTP + stdio) + REST + raw pages, API keys, rate limit, ETag, demand log.
- **M3:** `kbcore.query` (7 functions), `kb eval` + D26 gate vs `evals/baseline.json` (Recall@5 100, MRR 0.94).
- **M2:** models, vocab, loader, validator, SQLite/FTS5 index, generators, `kb validate` / `kb build`.
- **M1:** scope, taxonomy, facet vocab, 30 concepts (all grounded or approved exceptions), 10 component + 3 concept cards, 33 golden queries; all `reviewed: true`.
- **M0:** uv project, ruff / mypy strict / pytest / import-linter, CI without secrets, licences, CODEOWNERS.
- **Test guardrail** in `AGENTS.md`: no coverage-only tests.
- **Repo:** `main` is protected (checks `check` + `docker`, 1 code-owner approval, linear history). Agents work on branches and commit; the maintainer pushes and merges.

## Open / blocked
- **Licence vocab:** ISC, 0BSD, EUPL-1.2, the GPL-family "or later" ids, SUL-1.0 and a Commons Clause value were added (approved by the maintainer, 2026-12-23). Still without a value: a GPL-family licence that doesn't say "only" or "or later" (the facet is left out) and Firebird's two licences. Logstash, n8n, Neo4j, OpenFaaS and Firebird have no licence facet yet: a facet change needs human review.
- **Homepage claims (not fixed, needs data):** a repo that is the only one naming a homepage joins a repo-less listing (e.g. Wikidata) of that homepage, and so gains its sources and age evidence. Count how many real candidates depend on such a link before adding a rule.
- **LLM reviewer for quarantine:** proposed (advisor only vs. may release), undecided; needs a D33.
- **Catalog config (vocab, maintainer):** `distsys-for-fun-and-profit`, `google-sre-books`, `awesome-scalability` and `awesome-system-design` index pages list chapters or sections, not items, so `harvest: manual` may fit better.
- **Q5 public hosting:** undecided → blocks M4-6 (deploy workflow) and the hosted part of M4-7. Deploying needs `KB_API_KEYS` and the public host in `KB_ALLOWED_HOSTS`.
- **Self-sustaining cut:** the maintainer asked when the system becomes self-sustaining (answer: M7, plus parts of M8). A proposal to move watchers and the link monitor earlier is not written yet; it needs the maintainer's go-ahead.
- `gh` is installed and logged in (vt132). In Git Bash call it as `"/c/Program Files/GitHub CLI/gh.exe"`.
- Pin workflow actions to commit SHAs.

## Next steps (task IDs from docs/10)
1. Maintainer: refresh the licences (see In progress); decide the catalog config and licence vocab (see Open).
2. Maintainer: connect Claude Code to the KB (M4 exit check); decide Q5 → M4-6/M4-7.
3. M6: review the drafts, open the batch PR (`kb ingest pr`, then `--open`), then M6-6 (cards). The maintainer keeps keys in `.env` (git-ignored; `kb` loads it; agents can't read it).
4. Grow golden queries toward ~50 (scenario queries are weakest: MRR 0.71).

## In progress
- **M6-5 (branch `feat/m6-5-batch-pr`):** risk classes and `kb ingest pr` built and tested offline; no real PR opened yet. For the scheduled workflow the maintainer has to decide where the state DB lives and which token opens the PR (docs/10 M6-5).
- PR #5 follow-up (2026-12-23): all review findings are fixed and merged. On the machine with the state DB, run `kb ingest licences --refresh` once: it re-reads the licence files with the new rules and rebuilds the drafts ($0). Expect some drafts to move to quarantine.

## Local environment note
- The maintainer's machine is low on disk: don't install Python packages locally. Use ml-env for `python -m pytest` (core tests only; server tests need the extra); ruff, mypy, import-linter and server tests run via `sh scripts/ci-in-docker.sh`.
