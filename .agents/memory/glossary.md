# Glossary

Project terms, one line each, with the doc that defines them. Add a term when you introduce one.

| Term | Meaning | Defined in |
|---|---|---|
| **Component** | A concrete technology or service you can choose (Postgres, Kafka, Stripe) | docs/02 §2.1 |
| **Concept** | An idea (principle, pattern, technique, architecture style, framework, quality attribute). Concepts are also the tag pool | docs/02 §2.1 |
| **Entry** | One Markdown file in `kb/`: a component or a concept | docs/02 |
| **Category** | An entry's single home in the capability tree, e.g. `messaging/broker` | docs/02 §2.2 |
| **Tag** | A link from an entry to a concept. Must resolve to a concept id or alias | docs/02 §2.3 |
| **Alias** | An alternative name for a concept ("EDA" → `event-driven`). Used as the synonym dictionary | docs/02 §2.6, 03 §3.1 |
| **Facet** | A typed attribute you can filter on, with a fixed list of allowed values per category (`delivery`, `license`, `regions`) | docs/02 §2.3 |
| **Vocab** | The fixed lists of allowed facet values (`kb/vocab/`). Proposals wait in `proposed.yaml` | docs/02 §2.2 |
| **Level: stub / card / curated** | Entry depth: short definition → full decision card → card reviewed by a human with field notes | docs/02 §2.4 |
| **Decision card** | The standard `card` template: fit, avoid when, strengths, weaknesses, gotchas, scale & cost, alternatives | docs/02 §2.5 |
| **Candidate** | A possible new entry found by harvesters or discovery, not yet in `kb/` | docs/04 §4.2 |
| **Importance score** | Deterministic score used to rank candidates (stars, recency, source count, age…) | docs/04 §4.3 |
| **Triage** | A cheap LLM call that decides whether a candidate is in scope and where it belongs → stub | docs/04 §4.4 |
| **Watcher** | Code that detects upstream changes (releases, LICENSE hash, changelogs) | docs/04 §4.6 |
| **Demand log** | Anonymized query log; drives promotion and discovery | docs/03 §3.6 |
| **Gap analyzer** | Code that finds thin categories, orphan concepts and missing alternatives | docs/04 §4.6 |
| **Token ledger** | Local record of LLM spend; stops the queue at the monthly budget | docs/05 §5.6 |
| **Quarantine** | A holding state for flagged changes or entries; not served; needs a human decision | docs/08 §8.3 |
| **Pinned identity** | Canonical repo URL / homepage domain / package names recorded at creation; changes need a human | docs/08 §8.3 L4 |
| **Serve-safe linter** | Validation that keeps instruction-like text, raw HTML and stray links out of entries | docs/08 §8.3 L5 |
| **Golden set** | Curated eval data: golden queries, golden facts, reference lists | docs/09 §9.3 |
| **Task uplift** | How much better an agent does on design tasks with KB access than without | docs/09 §9.1 |
