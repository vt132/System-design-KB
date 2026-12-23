# 05: System Architecture

The system that hosts and maintains the KB is written in **Python**. (This is unrelated to the KB's *content*, which covers technologies in any language.)

## 5.1 Repository layout

```
repo/
  kb/                    # CONTENT: source of truth (Markdown, git, Obsidian vault)
    components/  concepts/  vocab/
  kbcore/                # schemas (Pydantic), loader, validator, index builder
  kbserver/              # FastAPI app: /mcp, /api, /raw, /llms.txt
  kbingest/              # harvesters, watchers, scoring, job queue, LLM workers
  evals/                 # golden queries/facts, reference lists, uplift tasks, judge rubric (see 09)
  docs/                  # these architecture docs
    diagrams/render.py   #   diagram source (Graphviz, Python)
    images/*.svg         #   generated diagrams
  scope.md
  LICENSE                # code: Apache-2.0
  LICENSE-CONTENT        # kb/: CC BY 4.0
  CONTRIBUTING.md
  SECURITY.md            # how to report poisoned / malicious entries
  .github/CODEOWNERS     # human review for scope, vocab, taxonomy, identity fields
  AGENTS.md              # single source of truth for AI-agent rules (all tools)
  CLAUDE.md              # imports AGENTS.md (Claude Code)
  .github/copilot-instructions.md   # points to AGENTS.md (Copilot code review)
  .gemini/settings.json  # makes Gemini CLI read AGENTS.md
  .agents/memory/        # shared, tool-agnostic memory: status, learnings, glossary
  .agents/skills/        # shared procedures (Agent Skills format); .claude/skills/ holds pointer stubs
```

Agent instructions follow a **single-source** rule: `AGENTS.md` holds every project rule, and each tool-specific file is a thin pointer to it. Shared project knowledge lives in `.agents/memory/` in the repo, not in any one agent's private memory, so contributors using different agents all see the same state.

[10 §10.2](10-implementation-plan.md) refines this into a single `uv` project with a `src/` layout (`src/kbcore`, `src/kbserver`, `src/kbingest`), optional extras, and import-linter boundaries (D27). This is a single repo for now. `kb/` may later move to its own repo so that content PRs and code PRs are kept apart.

## 5.2 Build pipeline

![Build and deploy: content changes from the GitHub Actions ingestion run and from contributors arrive as pull requests and merge into kb/ on main; CI then loads, validates, builds the index and the container image, and deploys to the container host (still open, Q5); any validation error fails the build.](images/build-deploy.svg)

| Step | What it does |
|---|---|
| Load & parse | Reads `kb/**/*.md`; parses frontmatter and splits sections |
| Validate | Schema, tag resolution, facet values, links, word budgets. **Any error fails the build.** |
| Build | `kb.sqlite` (FTS5, facets, facet vocab, aliases, edges, sections, provenance), generated `_index.md` files, `llms.txt`, build id |
| Evaluate | Golden queries through `kbcore.query` → `metrics.json`; **a Recall@5 drop of more than 3 points fails CI** (D26) |
| Package | Server image with `kb.sqlite` baked in (read-only) |

Commands: `kb validate` (exit 1 on errors, 2 on broken vocab) and `kb build --out build` (writes `build/kb.sqlite`, `build/llms.txt` and the gitignored `kb/**/_index.md`; refuses to write anything if validation fails). The build id is a hash of the entry and vocab files with line endings normalised, so Windows and Linux builds of the same content produce the same id. `kb eval` (exit 1 when the D26 gate fails, 2 when the index is missing or from another schema version) runs the golden queries against `build/kb.sqlite`; see [09 §9.4](09-quality-metrics.md).

The SQLite index is **never edited by hand** and is not committed. Builds are reproducible from `kb/`.

## 5.3 Package responsibilities

| Package | Responsibilities |
|---|---|
| `kbcore` | Pydantic models (`Component`, `Concept`, facet vocab), Markdown/frontmatter parsing, section splitting, validation, index building, query functions shared by every interface |
| `kbserver` | Thin adapters over the `kbcore` query functions: MCP (Streamable HTTP + stdio), REST + OpenAPI, static Markdown, `llms.txt`; auth, rate limiting, demand logging |
| `kbingest` | Harvesters, candidate store, duplicate removal and scoring, watchers, gap analyzer, job queue, LLM workers (triage / draft / update / discovery), token ledger, PR creation |

## 5.4 Technology choices

| Layer | Choice |
|---|---|
| Packaging / tooling | `uv`, `ruff`, `pytest` |
| Schemas | `pydantic` v2 |
| Markdown | `python-frontmatter`, `markdown-it-py` |
| Index / search | stdlib `sqlite3` with FTS5; `rapidfuzz` for fuzzy alias matching |
| Server | official `mcp` Python SDK (FastMCP) mounted in `FastAPI`; `uvicorn` |
| Fetching | `httpx` (ETag / conditional requests), `trafilatura` (main-content extraction), `feedparser` |
| Sources | GitHub REST/GraphQL, Wikidata SPARQL, CNCF landscape YAML, HN Algolia API |
| LLM | `google-genai` SDK; Gemini Batch API for bulk jobs |
| Job queue / state | SQLite (`kbingest` state DB, kept separate from the served index) |

## 5.5 Operations (target cost: ~$0 infrastructure)

| Concern | Approach |
|---|---|
| Scheduled ingestion | **GitHub Actions** cron runs `kbingest` and opens a PR with the LLM's changes |
| Review | PR diffs are the review step; auto-merge policy is open ([07](07-decisions.md)) |
| Deploy | On merge to main: validate → build index → build image → deploy |
| Hosting | **Local Docker first** (`compose.yaml`: read-only, non-root, localhost-only). Public hosting is **open (Q5)**. Requirements: runs that same stateless, read-only container; ideally scales to zero; free or near-free at low traffic |
| Ingestion state | The `kbingest` SQLite state DB is kept as a CI artifact or in a small storage bucket between runs |
| Secrets | Gemini API key, GitHub token, server API keys in CI secrets |

## 5.6 LLM budget (~$10/month)

| Control | Detail |
|---|---|
| Model tiers | Lowest tier `gemini-3.5-flash-lite` for triage, classification and updates; a stronger model only for card drafting if quality requires it (D32) |
| Batch API | All bulk jobs go through Batch (discounted, asynchronous) |
| Token limits per job | Input and output limits per task type |
| Local token ledger | Reserves the worst-case cost before every call or batch and settles it with the real usage, so in-flight work counts. A request that got no answer (timeout, Ctrl-C) stays reserved, because it may be billed; only a proven refusal releases it. `kb ingest collect` looks up cut-off batches by name and frees them if the provider still doesn't list them after an hour. Stops at the monthly budget and at each queue's share (provider billing can lag). Default budget $0 (`KB_LLM_MONTHLY_BUDGET_USD`) |
| Live price check | `kb ingest prices` compares `src/kbingest/llm/models.yaml` with Google's pricing page; spending is blocked unless that check passed within the last hour, for the prices now in the file (D32). A batch is settled at the prices it was sent at |
| Provider spend cap | Set a monthly cap below the credit amount (e.g. $9) as a second safety net |
| Budget split | Steady state: update / promote / discover / triage = ~55 / 25 / 15 / 5 % (to be tuned). **Bootstrap (approved 2026-12-07): triage 60 / update 20 / promote 15 / discover 5 %**, set with `KB_LLM_SPLIT` |
| Budget ceiling | $9/month (D32). The ledger refuses any budget above $9, so raising it is a reviewed code change. The AI Studio billing cap is a separate safety net |
| Credit applicability | **Verify** that the Google AI Pro credit covers Gemini API and Batch API usage; check what the free tier covers and its data-use terms |

Rough sizing: initial build ≈ a few thousand triage calls (~1–2k tokens each) + ~300 cards (~30k input / ~3k output each) → on the order of 10M input tokens. That is a small number of dollars at flash-lite-class pricing. Monthly upkeep is driven by changes and should cost less.
