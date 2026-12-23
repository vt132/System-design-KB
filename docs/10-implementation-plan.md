# 10: Implementation Plan

How we go from the design (docs 01–09) to working code. The plan is split into **milestones** with exit criteria, and each milestone into **tasks** small enough for one contributor (human or agent) to own.

## 10.1 Strategy

1. **Ship a useful KB before spending any LLM money.** Milestones M0–M4 produce a hand-curated KB served to agents over MCP, at **$0 of LLM spend**. That is the MVP. The automated pipeline (M5–M8) is added on top.
2. **Content and code are built side by side.** Seed entries (M1) are written while `kbcore` (M2) is built, and each validates the other.
3. **Deterministic layers first, LLM layers last.** This follows design principle 2 in [01](01-vision-and-scope.md).
4. **Every milestone ends with something that runs in CI.**

![Roadmap: M0 Foundation leads to M1 Content seed and M2 kbcore in parallel; both lead to M3 Query and evals, then M4 Serving, which completes the MVP at $0 LLM spend; after the MVP, M5 Ingestion without LLM, M6 LLM workers, M7 Growth loop and M8 Quality and ops follow.](images/roadmap.svg)

## 10.2 Code layout (refines [05 §5.1](05-system-architecture.md))

There is **one Python project** (`pyproject.toml`, managed with `uv`) in a `src/` layout, containing three import packages. Optional dependency groups keep each install small. **import-linter** enforces the package boundaries in CI.

```
pyproject.toml            # project "system-design-kb"; extras: [server], [ingest]; script: kb
src/
  kbcore/                 # deps: pydantic, pyyaml, markdown-it-py, rapidfuzz, typer (frontmatter parsed with pyyaml; no extra dep)
    models.py             # Component, Concept, Level, Kind, ConceptType, Links, Status, Source
    vocab.py              # taxonomy.yaml + facets/<domain>.yaml loading (path-keyed, inherited)
    loader.py             # walk kb/, parse frontmatter, split H2 sections
    validate/             # rules.py (02 §2.8), serve_safe.py (08 L5), report.py
    index/                # schema.sql, build.py (kb.sqlite), build_id.py
    generate/             # index_md.py (_index.md), llms_txt.py
    query.py              # tree, tag, search, get, compare, match, related (03 §3.4)
    evals.py              # Recall@k, MRR, nDCG over evals/queries.yaml (09)
  kbcli/                  # the `kb` command: validate | build | eval | serve | ingest …
    main.py               # its own package so kbcore never imports kbserver/kbingest (lazy imports would still break the contract)
  kbserver/               # extra [server]: mcp, fastapi, uvicorn
    app.py                # app factory: mounts /mcp, /api, /raw, /llms.txt; run_stdio
    mcp_tools.py          # MCP tools → kbcore.query (stateless Streamable HTTP + stdio)
    service.py            # the single path to kbcore.query: framing + demand log for every interface
    rest.py  static.py  framing.py  auth.py  ratelimit.py  etag.py  demand_log.py  settings.py  keys.py
  kbingest/               # extra [ingest]: httpx, trafilatura, feedparser, google-genai
    state/                # SQLite state DB + migrations (candidates, jobs, ledger, fetch cache)
    fetch/                # client.py (ETag, per-host limits, robots), sanitize.py (08 L1)
    harvest/              # cncf.py, wikidata.py, github.py, awesome_selfhosted.py, catalogs.py (D31)
    candidates/           # dedupe.py (canonical key), score.py (04 §4.3)
    report.py             # `kb ingest report`
    llm/                  # client.py, ledger.py, batch.py, prompts/*.md (versioned), workers/
    checks/               # grounding.py (L3), identity.py (L4), risk.py (L6)
    watch/  growth/  pr.py
tests/                    # mirrors src/; fixtures/mini_kb/ is a small, valid KB used by every test
kb/                       # content (02 §2.2); kb/vocab/taxonomy.yaml defines categories
evals/                    # 09 §9.3
```

Boundary contracts (import-linter, configured in `pyproject.toml`):
- `kbcore` imports none of `kbserver`, `kbingest`, `kbcli`.
- `kbserver` and `kbingest` don't import each other or `kbcli`.
- Only `kbingest` may import network or LLM clients (`httpx`, `requests`, `google.*`).

## 10.3 Milestones

Each task lists its ID, what it covers, what it depends on, a size (S < ½ day, M ≈ 1–2 days, L ≈ 3–5 days), and its **exit check**.

### M0: Foundation
Repo, tooling and CI. Exit: CI is green on an empty skeleton.

| ID | Task | Deps | Size | Exit check |
|---|---|---|---|---|
| M0-1 | `git init`, first commit, GitHub repo, private vulnerability reporting, branch protection on `main` | – | S | Repo exists; `main` is protected |
| M0-2 | `pyproject.toml` (uv, Python 3.12, extras, `kb` script), `src/` skeleton, ruff + mypy (strict on `kbcore`) + pytest config | M0-1 | S | `uv sync && uv run pytest` passes |
| M0-3 | import-linter contracts (§10.2) | M0-2 | S | Contract violation fails CI |
| M0-4 | CI workflow (`pull_request`, **no secrets**): ruff, mypy, pytest, import-linter | M0-2 | S | Runs on a PR from a fork |
| M0-5 | `LICENSE` (Apache-2.0, D21) + `LICENSE-CONTENT` (CC BY 4.0, D20); `.github/CODEOWNERS` once the GitHub handle is known | M0-1 | S | Files present |
| M0-6 | Update `AGENTS.md` "Commands" with the real commands | M0-2 | S | Commands match CI |

### M1: Content seed (runs alongside M2)
Taxonomy v1 and the hand-written quality bar. Exit: about 10 `card` entries plus the concepts they tag, all hand-checked.

**Status (2026-12-04): done.** The maintainer approved the 13 cards and all 30 concepts (`reviewed: true`). `reconciliation` and `log-compaction` are approved exceptions with `grounded: false` (no anchor catalog covers them).
- `scope.md`, `kb/vocab/taxonomy.yaml` (48 component + 7 concept categories), facet vocab for data, messaging and payment, and 27 concept stubs.
- 10 component cards and 3 concept cards, built from source-checked research (every changeable fact has a source URL and `as_of`).
- 33 golden queries.
- Checks run: a prototype of the M2 validator passes (tags, facets, links, sections, word budgets, no URLs or HTML in bodies), and 172 of 188 source URLs were confirmed. The other 16 are on mysql.com, which blocks automated checkers.
- Cards stay `reviewed: false` until the maintainer reviews them.
- **Maintainer review:** `scope.md`, taxonomy and facet vocab approved on 2026-12-04.
- **M1-8 done:** grounding added for all 30 concepts from 6 anchor catalogs and standards; 28 pass the rule; `reconciliation` and `log-compaction` are `grounded: false` and wait for approval. A prototype catalog harvester read 4 of the 6 catalogs automatically; the other 2 load their index dynamically (`harvest: manual`).

| ID | Task | Deps | Size | Exit check |
|---|---|---|---|---|
| M1-1 | `scope.md` with positive and negative examples (component-shaped libraries only, D18) | M0-1 | S | Maintainer approved |
| M1-2 | `kb/vocab/taxonomy.yaml`: category tree v1 (id, title, abstract) for components and concept groups | M1-1 | M | Maintainer approved; covers the seed entries |
| M1-3 | `kb/vocab/facets/*.yaml` for the first ~5 categories (data/relational, data/kv, messaging/broker, messaging/stream-log, payment/gateway) plus the shared facets | M1-2 | M | Values are enumerated, no free text |
| M1-4 | Concept seed: ~25 concept stubs (enough for every seed tag to resolve) | M1-2 | M | Each has id, aliases, abstract, parent |
| M1-5 | 10 seed component `card`s: Postgres, MySQL, Redis, Valkey, Kafka, Redpanda, RabbitMQ, NATS, Stripe, SePay | M1-3, M1-4 | L | `write-kb-entry` checklist passed; sources and `as_of` present |
| M1-6 | 3 seed concept `card`s: event-driven, outbox, idempotency | M1-4 | M | Same as above |
| M1-8 | Ground the seed concepts (D31): add `grounding` with catalog items + URLs to all 30 concepts; mark the ungrounded ones `grounded: false` for review | M1-4 | M | Every card has ≥ 2 sources, every stub ≥ 1, or is explicitly approved |
| M1-7 | `evals/queries.yaml`: ~30 golden queries over the seed (all four query types, dev/holdout split), growing to ~50 (D26) | M1-5 | S | Every expected id exists |

### M2: `kbcore`: models, validation, index
Exit: `kb validate` and `kb build` work on `kb/` and on the test fixtures, and builds are deterministic.

**Status (2026-12-04): done.** M2-0 to M2-8 and M2-4b are implemented and tested (62 tests).
- The real KB validates with 0 errors and 0 warnings.
- The build is deterministic: the same build id on Windows and in the Linux image.
- The Docker image now runs `kb build` and bakes `/opt/kb/kb.sqlite` in (`KB_INDEX`), which completes the remaining part of M4-5.
- CI runs `kb validate` and `kb build`.

| ID | Task | Deps | Size | Exit check |
|---|---|---|---|---|
| M2-0 | Spike: confirm FTS5 is available in the stdlib `sqlite3` on the CI image and on Windows; pick the tokenizer (`unicode61` + `remove_diacritics`, for Vietnamese) | M0-2 | S | Test asserts FTS5 works |
| M2-1 | Pydantic models for Component, Concept, frontmatter sub-models; `kind`-discriminated union | M0-2 | M | Round-trip tests on fixtures |
| M2-2 | `vocab.py`: load the taxonomy and facet vocab; resolve aliases | M2-1 | S | Unknown category or facet value raises an error |
| M2-3 | `loader.py`: walk `kb/`, parse frontmatter, split H2 sections, collect `[[wikilinks]]` | M2-1 | M | Fixture KB loads; section names match the templates |
| M2-4 | Validation rules from 02 §2.8: unique ids, path = category, tags resolve, facets allowed, links exist, required sections per level, word budgets, `as_of` present | M2-2, M2-3 | M | One failing fixture per rule; error messages give file and line |
| M2-4b | Grounding rule (02 §2.9): grounding sources exist in `concept-sources.yaml`; ≥ 1 for stubs, ≥ 2 distinct for cards, unless `grounded: false` | M2-4 | S | Failing fixtures |
| M2-5 | Serve-safe linter (08 L5): no body URLs or HTML, no hidden or bidi characters, no agent-directed instructions, marketing lexicon | M2-3 | M | Adversarial fixtures are rejected |
| M2-6 | Index builder: `schema.sql` (03 §3.3), FTS5 with column weights, aliases, facets, edges, sections; schema version | M2-4, M2-0 | M | Build succeeds; same input gives the same `build_id` |
| M2-7 | Generators: `_index.md` per tree node (keeps the hand-written intro block), `llms.txt` | M2-6 | M | Snapshot tests |
| M2-8 | CLI in `kbcli`: `kb validate`, `kb build` (typer), exit codes for CI | M2-4, M2-6 | S | Added to CI |

### M3: Query layer and retrieval evals
Exit: the 7 query functions work, and the retrieval eval runs in CI as a quality gate.

**Status (2026-12-04): done.** `kbcore.query` has `KbIndex` with `tree`, `get`, `tag`, `search`, `compare`, `match`, `related` (behaviour in [03 §3.4](03-retrieval-and-serving.md)). `kbcore.evals` and `kb eval` produce `metrics.json`, and CI enforces the D26 gate against `evals/baseline.json`.
- Index schema version 2 adds facet vocab, provenance (sources + grounding), display aliases and an entry-level `as_of`.
- Seed baseline: Recall@5 100% (33/33), MRR 0.94, nDCG@5 0.91. Scenario queries are the weakest (MRR 0.71). The golden set is still too small to tune ranking against, so the BM25 weights stay at their defaults.
- 81 tests.

| ID | Task | Deps | Size | Exit check |
|---|---|---|---|---|
| M3-1 | `query.tree`, `query.get` (whole entry or chosen sections) | M2-6 | S | Unit tests |
| M3-2 | `query.tag`: exact alias match → fuzzy match (`rapidfuzz`, with a threshold) → concept plus tagged entries grouped by category | M2-6 | M | Alias and typo tests |
| M3-3 | `query.search`: BM25 with column weights plus filters (kind, category, tags, facets) | M2-6 | M | Ranking tests on fixtures |
| M3-4 | `query.compare`, `query.match` (facet scoring: hard constraints filter, soft constraints score) | M2-6 | M | Constraint tests |
| M3-5 | `query.related` (typed graph neighbours) | M2-6 | S | Unit tests |
| M3-6 | Every result includes `level`, `reviewed`, `as_of` and the build id | M3-1..5 | S | Schema test |
| M3-7 | `kb eval`: Recall@5, MRR, nDCG by query type and split → `metrics.json`; CI gate (D26) | M3-3, M1-7 | M | The gate fails on a deliberate regression |

### M4: Serving (end of MVP)
Exit: Claude Code and one other MCP client can use the KB, both locally (stdio) and remotely (HTTP).

**Status (2026-12-04): M4-0 to M4-5 done; M4-6 is blocked on Q5; M4-7 has a local quick start.**
- **M4-0:** spike notes for mcp 2.3.0 are in `learnings.md` (FastMCP is now `MCPServer`; how to mount it; testing).
- **M4-1 to M4-4:** 7 MCP tools plus a `kb://{+path}` resource; REST + OpenAPI; raw pages; ETag; bearer keys (`kb keygen`); per-client rate limit; JSON demand log ([03 §3.5–3.6](03-retrieval-and-serving.md)).
- **Tests (offline):** in-memory MCP client contract tests, a real stdio subprocess, and HTTP tests.
- **Local checks:** the hardened image served REST, MCP over HTTP and MCP over stdio (`docker run -i … kb serve --stdio`).
- **Still to check by hand:** connecting from Claude Code and one other MCP client (the exit check).

| ID | Task | Deps | Size | Exit check |
|---|---|---|---|---|
| M4-0 | Spike: current MCP Python SDK API for stateless Streamable HTTP, mounting it in FastAPI, and in-memory client testing | M0-2 | S | Notes added to `learnings.md` |
| M4-1 | MCP tools over `kbcore.query`, with carefully written tool descriptions and responses framed as reference data (08 L8) | M3-6, M4-0 | M | Contract tests using an in-memory MCP client |
| M4-2 | `kb serve --stdio` | M4-1 | S | Works in Claude Code as a local MCP server |
| M4-3 | FastAPI app: `/mcp` (stateless), `/api/v1/*` REST + OpenAPI, `/raw/*`, `/llms.txt`; ETag = build id | M4-1 | M | HTTP tests |
| M4-4 | Bearer API keys, per-key rate limit, structured JSON demand log to stdout | M4-3 | M | Without a key → 401; over the limit → 429; log lines match the schema |
| M4-5 | Dockerfile (core + server extras, `kb.sqlite` baked in, read-only) | M4-3 | S | Image runs locally. **Done early as a walking skeleton:** `Dockerfile` + `compose.yaml` serve `/healthz` and `/version`, and CI builds and smoke-tests the image. Still to do: bake in `kb.sqlite` (after M2) |
| M4-6 | Deploy workflow (on `main` only, secrets used only here) → hosting target | M4-5, **Q5** | M | Public endpoint works with a key |
| M4-7 | MVP release: README quick-start for connecting an agent | M4-6 | S | A new user connects in under 5 minutes |

### M5: Ingestion without LLM
Exit: real candidate counts per category from the free sources, at $0.

**Status (2026-12-07): done.** `kb ingest harvest | score | report`, with the state DB at `.cache/ingest/state.sqlite`.
- **Live run, all four sources:**
  - mentions: CNCF 1,488 · awesome-selfhosted 1,349 · GitHub 1,570 · Wikidata 233;
  - after merging: **4,036 candidates**, 245 of them confirmed by ≥ 2 sources;
  - all 10 KB components recognised;
  - all 10 `harvest: auto` anchor catalogs harvested (GitHub READMEs are tried as `README.md`, then `readme.md` / `Readme.md`).
- **Highest-scoring candidates not yet in the KB:** Caddy, NGINX, Prometheus, OpenSearch, Elasticsearch, Traefik, ClickHouse.
- **Credentials:** Wikidata needs `KB_INGEST_CONTACT` (the repo URL is used); GitHub needs `GITHUB_TOKEN`.
- **Catalog finding for the maintainer:** `distsys-for-fun-and-profit`, `google-sre-books`, `awesome-scalability` and `awesome-system-design` index pages list chapters or sections, not items, so `harvest: manual` (or `usage: discovery`) may suit them better.

| ID | Task | Deps | Size | Exit check |
|---|---|---|---|---|
| M5-1 | State DB + migrations (candidates, sources, jobs, fetch cache, ledger) | M0-2 | M | Migration tests |
| M5-2 | Fetcher: httpx, ETag/conditional requests, per-host rate limits, robots.txt, generic user agent | M5-1 | M | Tests with recorded HTTP (respx) |
| M5-3 | Sanitizer (08 L1): plain text, strips hidden content, flags injection phrases | M5-2 | M | Adversarial fixtures |
| M5-4 | Harvesters: CNCF landscape, Wikidata SPARQL, GitHub GraphQL, awesome-selfhosted-data | M5-2 | L | Each produces normalized candidates |
| M5-4b | Anchor-catalog harvester (names + URLs from `concept-sources.yaml` index pages), grounding-gap report, monthly catalog watcher (D31) | M5-2 | M | Coverage report per catalog |
| M5-5 | Duplicate removal (canonical key) + importance score (04 §4.3) | M5-4 | M | Merge tests |
| M5-6 | `kb ingest report`: candidate counts and score distribution per category | M5-5 | S | Report produced from real data |

### M6: LLM workers
Exit: one budgeted triage batch produces stubs as a PR that passes every gate.

**Status (2026-12-07): M6-0 to M6-2 done; no money spent.**
- **M6-0:** spike results are in D32 (proposed); the SDK notes are in `learnings.md`.
- **M6-1:** `kbingest/llm/` has:
  - `ledger.py`: reserve → settle, hard stop per month and per queue, default $0;
  - `pricing.py`: live price guard, 1-hour freshness;
  - `client.py`: a Gemini backend, a fake backend, and `LLMClient.call` (price guard → reserve → call → validate → settle → record).
- **M6-2:** `prompts/triage.md` (version recorded as `id@version+sha8`) and `schemas.py` (`TriageOutput`).
- **Live check:** D32 approved; `kb ingest llm-check` verified the key, ledger and thinking settings ($0.000239).
- **M6-3 built and tested offline** (the exit check):
  - `kb ingest triage [--limit N] [--dry-run]`, `kb ingest collect`, `kb ingest drafts`;
  - batch submit and collect with ledger reservation (`llm/batch.py`); collect is one transaction, and a cut-off submission is found again by its job name;
  - triage worker (`llm/workers/triage.py`): README excerpts, deterministic facets and links, serve-safe and collision checks, then `kb validate` on a copy of the KB, giving `draft` / `quarantined` / `rejected`;
  - dry run on 200 real candidates: ~$0.18 expected, $0.30 reserved, 12 flagged by L1 (8 of them on a bare "you must").
- **L1 tuning (D25):** only the excerpt sent to the LLM is checked, and the bare "you must" was dropped (12 flags → 0).
- **First real batch** (200 candidates, maintainer, 2026-12-07): **$0.13**.
  - On collect, only 23 answers were valid. The schema was stricter than the prompt (it required `reason`, forbade extra fields and rejected `""`), and the Batch API didn't appear to enforce `responseJsonSchema`.
  - After the schema fix, SPDX licence normalisation, and accepting an OSI licence as support for "open source", `kb ingest reprocess` re-checked the stored answers at $0: 193 valid, 155 in scope, giving **137 drafts, 17 quarantined, 1 rejected**.
  - A review of the quarantine (2026-12-23) found licence terms dropped silently, non-Markdown READMEs missed, and bare `GPL-3.0` read as "only". After the fixes and the well-known exemption: **132 drafts, 22 quarantined, 1 rejected**. `kb ingest triage --redo KEY` re-sends chosen candidates.
  - 16 of the quarantined entries were rewritten and added to `kb/`, then checked against their sources and approved (`reviewed: true`). The licence-file check then found incomplete licence data in about 20 of the remaining drafts.
- **After the PR #5 review (2026-12-23):** the triage prompt is version 5, `kb ingest drafts --out` refuses a folder that holds an earlier export, and stored licence files need one `kb ingest licences --refresh` (edition folders are now listed, not guessed).
- **M6-4 built and tested** (`kbingest/checks/`): L3 grounding and L4 identity checks on every draft; the exit check is `tests/test_checks.py` (bad outputs are quarantined). See docs/08 for the rules.
- **M6-5 built and tested offline** (2026-12-23), except for the scheduled workflow:
  - `checks/risk.py` assigns the risk class (08 L6);
  - `kb ingest pr [--batch N] [--only ID]` re-checks a batch's drafts against the current KB and shows the PR. With `--open` it creates the commit, branch and PR through GitHub's API (`pr.py`). It refuses if the local `kb/` differs from `main`, finishes an interrupted run instead of opening a second PR, and never proposes a draft twice unless `--only` names it;
  - **still open (exit check):** a workflow needs the state DB, which is only on the maintainer's machine, and a token. With the workflow's own `GITHUB_TOKEN`, CI on the PR waits until a person approves the run; a GitHub App or a personal access token avoids that. Both are the maintainer's choice.

| ID | Task | Deps | Size | Exit check |
|---|---|---|---|---|
| M6-0 | Spike: Gemini model names, pricing, Batch API and structured output in the current `google-genai` SDK; whether the credit applies (D22) | – | S | Decision recorded |
| M6-1 | LLM client wrapper + **token ledger with a hard stop** + a fake client for tests | M6-0, M5-1 | M | The ledger blocks a call that would exceed the budget |
| M6-2 | Versioned prompts (`prompts/*.md`) + Pydantic output schemas | M6-1 | S | Prompt version recorded with every output |
| M6-3 | Triage worker → stub drafts (batch) | M6-2, M5-5 | M | Offline test with fixture outputs |
| M6-4 | Grounding (L3) and identity / anomaly checks (L4) | M6-3 | M | Bad outputs are quarantined |
| M6-5 | Risk-class assignment (L6, D19) + PR creation (one PR per batch) | M6-4 | M | A test PR is opened by the scheduled workflow |
| M6-6 | Card-draft worker (curated source list per entry, 20–40k tokens) | M6-4 | L | Cards pass `kb validate` and the serve-safe linter |

### M7: Growth loop
Exit: the scheduled pipeline keeps the KB current and fills gaps with no manual steps.

Tasks:
- **Watchers:** releases and LICENSE hash, with adaptive intervals (04 §4.6).
- **Update worker.**
- **Gap analyzer.**
- **Demand-log import:** daily pull of server logs into the state DB, with per-client caps (08 L7).
- **Concept-proposal counter.**
- **Scheduled ingest workflow:** GitHub Actions cron.
- **Budget split per queue.**

### M8: Quality & operations
Exit: the `metrics.json` trend and the public quality page are live.

Tasks:
- **Freshness checks against the APIs.**
- **Link monitor (08 L9).**
- **Golden-facts gate.**
- **Weekly audit sampler**: a script that produces a checklist.
- **Quality page** (static).
- **Monthly uplift eval.**
- **LLM judge**, once the budget allows (D30; human audit until then).

## 10.4 Cross-cutting rules

- **Definition of done for every task:**
  - tests pass offline;
  - docs are updated if behaviour changed;
  - `AGENTS.md` commands are updated if new commands were added;
  - `.agents/memory/status.md` is updated.
- **Testing:**
  - `tests/fixtures/mini_kb/` is the shared fixture;
  - HTTP is mocked with `httpx.MockTransport` (no extra dependency);
  - the LLM is replaced by a fake client;
  - no test spends money or needs the network.
- **Config:** environment variables read in one place per package (`kbserver/settings.py`; no extra dependency); secrets come only from the environment; `.env.example` documents the variables.
- **Spikes first:** milestones whose libraries move fast (M4 MCP SDK, M6 Gemini SDK) start with a short spike that verifies the current API and records it in `learnings.md`.
- **Claiming work:** one GitHub issue per task ID. Assign yourself before starting, and list it under "In progress" in `status.md`.

## 10.5 Decisions needed while coding

Q1–Q4 and Q6–Q14 were resolved as **D18–D30** in [07](07-decisions.md). One question is still open:

| ID | Question | Needed by | Status |
|---|---|---|---|
| Q5 | Hosting target for the server | M4-6 | Open: the Cloud Run lean was not accepted. Compare options before M4 |

## 10.6 First tasks to pick up

1. **M0-1 → M0-4**: repo, tooling, CI. Unblocks everything else.
2. **M1-1 → M1-3**: `scope.md`, taxonomy and facet vocab. Needs the maintainer.
3. **M2-0 → M2-3**: FTS5 spike, models, vocab, loader. Can start as soon as M0-2 lands.
