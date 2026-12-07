# 07: Decisions Log

## Decided

| # | Decision | Rationale |
|---|---|---|
| D1 | **No embeddings / vector DB.** Retrieval uses the hierarchical index, tags/aliases, FTS5 (BM25) and facets | Cost, determinism, transparency; the KB is curated, so lexical and structural retrieval is enough |
| D2 | **No LLM at query time.** The server only retrieves; client agents write the answer | Clients are LLMs already; the whole budget goes into building and maintaining the KB |
| D3 | **Markdown in git is the source of truth**; SQLite, `_index.md` and `llms.txt` are build artifacts | Reviewable diffs, rollback, Obsidian compatibility, reproducible builds |
| D4 | **The taxonomy tree is organized by capability**; how-to-design is a tag; how-to-get (`self_hosted` / `managed` / `saas`) is a facet | Competing alternatives sit next to each other (Keycloak beside Auth0) |
| D5 | **Stable slug IDs**, separate from the folder path; one home per entry | Moving entries never breaks links |
| D6 | **Concepts are the tag pool.** Every tag must resolve to a concept id or alias | Controlled vocabulary, synonym dictionary, Obsidian-style hashtags for people and LLMs |
| D7 | **Tags and facets are kept separate** | Tags describe relations; facets are attributes you can filter on, with fixed allowed values |
| D8 | **Depth is a level each entry moves up through**: `stub` → `card` (default) → `curated`; no docs-mirror level | Wide, cheap coverage plus depth where it matters; avoids staleness and copyright problems |
| D9 | **Interfaces:** MCP Streamable HTTP (stateless) + stdio, REST + OpenAPI, static Markdown + `llms.txt`; no A2A | Reaches every kind of agent, local or remote |
| D10 | **The orchestrator is code**; LLM "subagents" are narrow structured-output calls; only discovery may loop, with hard limits | Predictable cost and behaviour |
| D11 | **Growth uses a candidate pipeline**: structured registries → duplicate removal → deterministic scoring → LLM triage → stub; then demand- and gap-driven growth | Grows on its own while keeping LLM spend low |
| D12 | **The host system is written in Python** (`kbcore`, `kbserver`, `kbingest`) | Project requirement |
| D13 | **Public from day one:** code Apache-2.0, content CC BY 4.0; summaries in our own words; provenance kept private | Avoids a licensing cleanup later |
| D14 | **LLM provider:** Gemini via Google AI Studio, ~$10/month credit, Batch API for bulk work | Available credit |
| D15 | **Treat all inputs as untrusted; defend in layers (L1–L9).** Untrusted text can only become data in fixed fields; identity, license and link changes always need a human; flagged changes are quarantined; served content is framed as data | The KB writes itself and AI agents act on it, so poisoning is both a supply-chain and a prompt-injection risk ([08](08-threat-model-and-poisoning.md)) |
| D16 | **Measure quality with five headline metrics** (Recall@5 on golden queries, key-fact accuracy, freshness against APIs, zero-result rate + reference coverage, agent task uplift); deterministic checks in CI, small human/LLM-judged samples weekly/monthly; the judge is a different model family from the writer | Retrieval is the product for agents; cheap checks run often, expensive ones are sampled ([09](09-quality-metrics.md)) |
| D17 | **`AGENTS.md` is the single source of truth for AI-agent rules.** Tool files (`CLAUDE.md`, Copilot, Gemini) are thin pointers; shared memory is in `.agents/memory/`; procedures are in `.agents/skills/`; no symlinks | Contributors use different agents; one file avoids rules drifting apart; symlinks break on Windows (see `CONTRIBUTING.md`) |
| D18 | **Libraries:** only "component-shaped" libraries are in scope for v1 (job queues, workflow engines, data-layer ORMs); general utility libraries are out (resolves Q1) | Keeps the candidate pool focused on things an architect places in a design ([01](01-vision-and-scope.md)) |
| D19 | **Auto-merge only the low-risk change classes** in [08 §8.3 L6](08-threat-model-and-poisoning.md), with sampled audits and a visible `reviewed` flag (resolves Q2) | Lets the KB grow on its own without letting poisoning through |
| D20 | **Content license: CC BY 4.0** (resolves Q3) | Easiest for agents and companies to reuse, with attribution |
| D21 | **Code license: Apache-2.0** (resolves Q4) | Permissive, with an explicit patent grant |
| D22 | **Gemini specifics are verified in spike M6-0** before any worker is written: models, pricing, Batch API, whether the credit applies, free-tier terms (resolves Q6) | These change often; checking at build time beats guessing now |
| D23 | **One repo** for code and content for now (resolves Q7) | Simpler while the project is small; can be split later |
| D24 | **Thresholds N, k and the score weights are tuned from bootstrap data** (M5) rather than fixed up front (resolves Q8) | Real candidate distributions are needed to set them |
| D25 | **Poisoning-defence parameters start strict** and are loosened based on how much ends up in quarantine (resolves Q9) | Reviewing false alarms costs less than missing poisoned content |
| D26 | **Golden set starts at ~30 queries** over the seed (all query types) and grows to ~50; **CI fails on a > 3-point Recall@5 drop** (resolves Q10) | Enough signal to catch regressions without slowing contributors |
| D27 | **Packaging: one `uv` project** with extras `[server]` / `[ingest]`, a `src/` layout, and import-linter boundaries (resolves Q11) | One lockfile and one CI; package boundaries are still enforced |
| D28 | **Categories are defined in a single `kb/vocab/taxonomy.yaml`** (resolves Q12) | One reviewable file for the taxonomy, protected by CODEOWNERS |
| D29 | **Demand log = structured stdout logs**, pulled daily into the ingest state DB; the exact pull mechanism depends on Q5 (resolves Q13) | Keeps the server stateless and free |
| D30 | **Content-quality judging is a human audit only** until the budget allows a second model family as judge (resolves Q14) | Keeps the $10/month budget for building the KB |
| D31 | **Concepts are grounded in anchor catalogs** (`kb/vocab/concept-sources.yaml`): stubs need ≥ 1 grounding reference, cards ≥ 2 from different sources; auto-created concepts must match a catalog item, otherwise maintainer review; catalogs are harvested for names + URLs only, never text (maintainer request, 2026-12-04) | Keeps the shared vocabulary tied to established literature instead of drifting into invented terms ([02 §2.9](02-knowledge-model.md)) |

| D32 | **LLM setup (M6-0 spike; approved by the maintainer 2026-12-07):**<br>• Gemini API with a **paid** key funded by the Google AI Pro credit ($10/month; each grant lasts 12 months). The free tier lets Google use prompts and responses to improve products; the paid tier doesn't.<br>• **The lowest model tier is `gemini-3.5-flash-lite`** (maintainer, 2026-12-07); older models aren't used. Triage uses it through the **Batch API** ($0.15 / $1.25 per 1M input/output tokens, half the standard price). The card-writing model is chosen at M6-6 from measured quality.<br>• The **local ledger is the hard stop**: default $0; the budget is **$9/month** (`KB_LLM_MONTHLY_BUDGET_USD`), and the code refuses any budget above a $9 ceiling, so raising it needs a reviewed code change. The AI Studio billing cap (set by the maintainer) is a separate net. The AI Studio project spend cap is a second net only: it is experimental, lags about 10 minutes, and batch jobs can exceed it.<br>• Reviewed prices live in `src/kbingest/llm/models.yaml`. **Spending is blocked unless `kb ingest prices` confirmed them against the live pricing page within the last hour** (maintainer request: prices can change abruptly). A parsed page never lowers a cost estimate, and a mismatch needs a reviewed update (resolves D22) | Cheapest model the maintainer accepts; paid tier keeps prompts out of training; only a local ledger plus a live price check react before money is spent ([05 §5.6](05-system-architecture.md)) |

## Open questions

| # | Question | Options | Current lean |
|---|---|---|---|
| Q5 | Hosting target | Cloud Run vs. Fly.io / Railway / a VPS / other | **Undecided:** the maintainer did not accept the Cloud Run lean. Compare options before M4-6 |

## Next steps

Coding milestones, tasks and their order are in **[10: Implementation plan](10-implementation-plan.md)**. The first tasks are M0-1 → M0-4 (repo, tooling, CI), then M1 (scope, taxonomy, seed content) and M2 (`kbcore`) in parallel.
