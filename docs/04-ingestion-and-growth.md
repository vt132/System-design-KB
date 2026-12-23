# 04: Ingestion & Growth

The KB must grow its component and concept pools **without a human adding entries by hand**. The approach is a **candidate pipeline** rather than a general web crawler:

1. Cheap, structured sources produce a large pool of candidates for $0.
2. Deterministic code removes duplicates and scores them.
3. The LLM sees only candidates that pass the threshold.
4. The KB's own gaps and its query misses decide what to look for next.

![Bootstrap pipeline in five phases: Phase 0 seeds the taxonomy (LLM proposes, human approves); Phase 1 collects candidates from registries and grounded search; Phase 2 removes duplicates and scores; Phase 3 runs LLM triage into stubs; Phase 4 promotes the top entries per category to cards through a pull request.](images/bootstrap-pipeline.svg)

## 4.1 Phase 0: Taxonomy seed (the one manual step)

Everything downstream classifies *into* the taxonomy, so it must exist first. One LLM pass proposes categories and concepts from structured sources. A human reviews the result and freezes it as **taxonomy v1**.

| Seed for | Sources (use facts and names, never copy text) |
|---|---|
| Component categories | CNCF `landscape.yml` categories, awesome-selfhosted-data categories, dbdb.io taxonomy |
| Concepts / patterns | system-design-primer (CC BY 4.0), microservices.io pattern list, Fowler's EAA catalog, Enterprise Integration Patterns, Azure Cloud Design Patterns, DDIA table of contents |
| SaaS categories | `public-apis/public-apis` categories, plus a **region × capability grid** |

`scope.md` (see [01](01-vision-and-scope.md)) is written in this phase. Every triage prompt includes it.

**Concept seeding is anchored (D31):** a deterministic harvester reads the index pages of the anchor catalogs in `kb/vocab/concept-sources.yaml` and collects item names and URLs (never their text). Seed concepts are taken from items that appear in **≥ 2 catalogs**, which is a cheap signal that a term is established rather than one author's coinage.

## 4.2 Phase 1: Collecting candidates (deterministic, $0)

Prefer **structured registries and APIs over scraping pages**:

| Source | What it provides | Notes |
|---|---|---|
| CNCF `landscape.yml` | ~1,000+ cloud-native projects with category and maturity | The best single seed |
| Wikidata SPARQL | Software items with license, website, repo | **CC0** |
| dbdb.io | ~1,000 databases with architecture attributes | Check license and terms |
| awesome-selfhosted-data | Structured YAML: category, license, source | Self-hosted alternatives to SaaS |
| GitHub Search / GraphQL | Topic-based queries with star and activity filters | GraphQL fetches ~100 repos per query |
| public-apis, APIs.guru | SaaS / API providers by category | Seed for third-party services |
| HN Algolia API | Show HN posts and category-keyword stories | Surfaces uncommon tools |
| Engineering-blog RSS | "Company X adopted Y" mentions | Adoption signal, niche discovery |
| arXiv (cs.DB, cs.DC), jepsen.io | Research systems, correctness analyses | Mainly feeds concepts and gotchas |

**Third-party SaaS has no registry**, especially regional services. Seed it with a **region × capability grid**: e.g. `{VN, Global} × {payment, SMS/OTP, eKYC, email, e-invoice, shipping, maps}`. Each cell is one grounded-search discovery task (Gemini Search grounding or a search API; check current quotas).

## 4.3 Phase 2: Removing duplicates and scoring (deterministic)

The same product shows up from several sources. Each candidate gets a **canonical key**, in priority order: GitHub repo URL → Wikidata QID → homepage domain. Candidates are merged into a `candidates` table that keeps every source that mentioned them.

```
importance = w1·log(stars) + w2·recency(pushed_at, last_release)
           + w3·source_count              # agreement across sources beats raw stars
           + w4·cncf_maturity + w5·age_bonus(>12 months)
           − penalties(archived, no release in 18 months, fork)
```

`source_count` and the age bonus are also the defence against **hype and bought stars**.

As implemented (`kbingest/candidates/`, M5-5):
- **Weights:** w1 = 1.0 (log10 stars), w2 = 1.5 (recency), w3 = 1.5 (source count), w4 = 1.0 (maturity), w5 = 0.5 (age).
- **Terms:**
  - recency falls linearly from 1 (activity today) to 0 at 18 months;
  - maturity scores graduated 1, incubating 0.6, sandbox 0.3;
  - the age bonus applies above 12 months;
  - penalties are archived −3 and fork −2.
- **Merging:** a repo or a QID always merges mentions. A homepage (host + path, not the bare domain) merges only mentions that have no repo, and joins a repo group only if exactly one repo group uses that homepage. Vendors share domains across products, so a homepage never merges two repos.
- **Names:** a candidate takes a curated source's name that matches its repo, otherwise the most common curated name. GitHub names are only repo slugs ("server" for mariadb/server), so they are a last resort.
- **Latest run only:** only mentions from each source's latest successful harvest count, so items that a source drops also drop out of the candidates.

## 4.4 Phase 3: LLM triage → stubs

Candidates above a threshold get one batch LLM call (flash-lite-class model; ~1–2k input tokens: metadata, start of the README, `scope.md`). Output is structured and validated:

```json
{"in_scope": true, "category": "messaging/broker", "abstract": "...",
 "tags": ["pub-sub", "at-least-once"], "proposed_new_category": null, "confidence": 0.86}
```

Valid, in-scope results become `stub` entries. Even thousands of candidates cost only cents.

As implemented (M6-3):
- **Output:** the answer also carries `what_it_is` (2–4 sentences), which becomes the stub's only section.
- **Deterministic fields:** links (homepage, repo), the `license` facet (SPDX ids from the harvested data that are in the vocab) and `maintenance` (from archive status and last activity) are filled in by code, never by the LLM (docs/08 L3).
- **One draft per candidate and per id:** a draft is removed when its answer no longer passes the schema or a newer answer says out of scope. If two candidates would get the same entry id, the more important one keeps it and the other is quarantined.
- **Checks on each draft:**
  - the category must exist and the id must not collide with an existing entry, else it is rejected;
  - tags must resolve to concepts, else they are dropped;
  - the serve-safe rules, injection flags from the README (L1) and confidence below 0.5 send it to quarantine;
  - finally `kb validate` runs on a temporary copy of the KB.
- **Pull request (M6-5):** `kb ingest pr` turns a batch's accepted drafts into one PR with its risk class (docs/08 L6). Quarantined and rejected drafts never get in.

## 4.5 Phase 4: Promotion to cards

- **During bootstrap:** per-category quotas. The top ~10 per category by importance get full `card`s (~300 cards), so every category is useful on day one.
- **In steady state:** promotion priority = importance × demand (fetches and query hits from the demand log).
- **Card workers** get a curated, short list of source URLs per entry (README, architecture/concepts page, changelog, limits/pricing page), about 20–40k tokens in total. They never get a whole docs site.
- Workers write **in their own words from extracted facts**. For key facet values they attach a supporting quote. Code checks that the quote appears in the fetched text, and the quote is stored in the **private** ingestion cache, never in `kb/`.

## 4.6 The self-growth loop (steady state)

![Self-growth loop: watchers, the demand log, the gap analyzer and harvesters fill the UPDATE, PROMOTE, DISCOVERY and TRIAGE queues; a token ledger gates LLM workers; their output is validated, lands as a pull request, merges into kb/, and is rebuilt and served; agent usage feeds back into the demand log.](images/growth-loop.svg)

The budget split is a starting point, to be tuned with real data.

### Watchers (keeping entries up to date)
- GitHub releases and **LICENSE file hash**, using ETag conditional requests (a 304 response doesn't count against the rate limit).
- Changelog RSS/Atom, sitemap `lastmod`, HTTP `Last-Modified`.
- Change detection hashes the **extracted main content per section**, never raw HTML, to avoid false triggers from navigation, timestamps and banners.
- **Adaptive intervals:** no change → double the interval (up to 90 days); change → reset to the minimum.
- Archived repo or no commits in 18 months → `maintenance: inactive`, deterministically, with no LLM call.
- License change → high-priority re-card.
- **Catalog watcher:** re-harvest the anchor catalogs' index pages monthly. A renamed, moved or removed item flags the concepts grounded on it.

### Demand log (the strongest signal once the KB is live)
- Zero-result searches and unresolved `kb_tag` terms → discovery tasks.
- Frequently fetched stubs → promotion.

### Gap analyzer (growth driven by the KB's structure)
- Categories with fewer than *k* entries, or with no self-hosted / no SaaS option.
- Concepts with no linked components.
- **Grounding gaps:** anchor-catalog items with no matching concept (candidates for new concepts), and concepts with no grounding (flagged for review).
- Products named in an `Alternatives` section that don't exist in the KB.
- Each gap becomes a targeted query ("open-source alternatives to X", "managed X in region Y").

### Concept growth
- When card workers propose tags that don't exist, the proposals go into a counter in `vocab/proposed.yaml`.
- A term proposed by **≥ N different entries** becomes a concept stub automatically **only if it matches an anchor-catalog item** (exact or fuzzy match on the name or an alias). Grounding is attached automatically ([02 §2.9](02-knowledge-model.md)).
- A frequent term that matches **no** catalog goes to maintainer review instead. That is where invented or vendor-marketing terms would otherwise get in. Below the threshold, a term is treated as noise.

## 4.7 Orchestration model

- The **orchestrator is code, not an LLM**: a SQLite-backed job queue with typed tasks.
- Each "subagent" is a **narrow, single-purpose LLM call with structured output**: triage, draft card, update card, place in taxonomy.
- Only **discovery** may run a bounded agent loop with tools (search → read → decide), with hard limits on steps, tokens and new candidates per run.
- Bulk work goes through the **Gemini Batch API** (discounted, asynchronous).
- All LLM output is validated with Pydantic and the vocab rules before it can reach a PR.

## 4.8 Guardrails

| Risk | Guardrail |
|---|---|
| Runaway cost | Budget split per run, local token ledger (provider billing can lag), maximum new stubs/cards per run, provider-side spend cap |
| Scope creep | `scope.md` in every triage prompt; `in_scope: false` results are logged for spot checks |
| Taxonomy sprawl | New categories need ≥ N candidates requesting them, then go to a **human approval queue** |
| Quality drift | Merge by risk class: only low-risk changes auto-merge ([08 §8.3 L6](08-threat-model-and-poisoning.md)); ~10% weekly sample audit; `reviewed` flag visible publicly |
| Hype / spam | Multi-source requirement, minimum age, inclusion policy applied in triage |
| **Poisoning / injection** | Sanitize fetched content, workers with no tools and schema-only output, grounding against pinned domains, identity pinning, serve-safe linter, quarantine: see **[08](08-threat-model-and-poisoning.md)** |
| Rate limits & ToS | APIs first, ETags, per-host rate limiting, robots.txt respected for pages, generic user agent; a contact URL is added from `KB_INGEST_CONTACT` (Wikimedia throttles clients without one) |

## 4.9 Bootstrap timeline

1. **Week 1:** taxonomy v1 + `scope.md` (manual review); harvesters for CNCF, Wikidata, GitHub, awesome-selfhosted-data.
2. **Week 2:** duplicate removal and scoring; triage batch → ~1–3k stubs; ~10 hand-written seed cards set the quality bar.
3. **Week 3:** card batch for the top ~10 per category; region × capability grid for SaaS.
4. **Ongoing:** watchers and gap analyzer on a schedule; the demand log takes over once agents use the KB.
