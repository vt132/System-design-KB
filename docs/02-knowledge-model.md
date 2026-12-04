# 02: Knowledge Model

## 2.1 Two entry types, one graph

| Type | What it is | Example |
|---|---|---|
| **Component** | A concrete technology or service you can choose | `postgres`, `kafka`, `stripe`, `sepay` |
| **Concept** | An idea: principle, pattern, technique, architecture style, framework, quality attribute | `event-driven`, `outbox`, `idempotency`, `cap`, `ddd` |

Concepts also serve as the **keyword/tag pool**. Every tag on any entry must resolve to a concept, either by its id or by one of its aliases. The result is one graph:

- **concept ↔ concept**: typed relations (`requires`, `often-with`, `contrasts`, `parent`)
- **component → concept**: tags ("implements, supports or is described by this concept")
- **component ↔ component**: `alternatives`, each with a one-line "choose X instead when…"

![Knowledge model: components sit in capability folders (messaging/stream-log, messaging/broker, data/relational, payment/gateway); tag edges connect them to concepts (event-driven, consensus/raft, outbox, idempotency, webhooks); concepts connect to each other with requires, often-with and contrasts edges; components connect to alternatives.](images/knowledge-model.svg)

## 2.2 Taxonomy: organized by capability

The folder tree describes **what something is (its capability)**. It does not describe how you design with it or how you get it. Those are separate axes, so they live elsewhere:

| Axis | Where it lives | Example |
|---|---|---|
| What it is (capability) | **Folder path** (the tree) | `data/relational`, `messaging/broker`, `payment/gateway` |
| How you design with it | **Concept tags** | `event-driven`, `cqrs` |
| How you get it | **Facet** `delivery_model` | `self_hosted`, `managed`, `saas` |

Reason: alternatives that compete belong side by side. Keycloak (self-hosted) and Auth0 (SaaS) both sit in `identity/auth`. Elasticsearch and Algolia both sit in `search/full-text`. A top-level "Third-party" branch would separate them.

```
kb/
  components/
    data/relational/        postgres.md  mysql.md  neon.md
    data/kv/                redis.md  valkey.md
    messaging/broker/       rabbitmq.md  nats.md
    messaging/stream-log/   kafka.md  redpanda.md
    identity/auth/          keycloak.md  auth0.md
    payment/gateway/        stripe.md  sepay.md
  concepts/
    architecture-style/     event-driven.md  microservices.md
    pattern/                outbox.md  saga.md  cqrs.md
    distributed/            cap.md  idempotency.md  consensus.md
    framework/              ddd.md  c4-model.md  twelve-factor.md
  vocab/
    taxonomy.yaml           # every category path, with title + abstract (D28)
    facets/<domain>.yaml    # allowed facet keys/values per category path; children inherit parents' facets; "*" = all components
    proposed.yaml           # vocab/tag/category proposals waiting for approval
```

Rules:

- **IDs are stable slugs** (`postgres`), unique across the whole KB. The folder path is a property of an entry, not its identity. Moving an entry to another category never breaks links.
- Each entry has exactly **one home** in the tree. Everything that cuts across categories is expressed with tags and edges.
- **`_index.md` files are generated** by `kb build` (gitignored) for every category with entries: the category's title and abstract from `taxonomy.yaml`, links to subcategories with entry counts, and one line per entry (abstract, level, reviewed). These files are the "entry markers" agents and people use to browse. To change the text, edit `taxonomy.yaml` or the entry, never the generated file.
- The tree is changed only through the taxonomy approval queue (see [04](04-ingestion-and-growth.md)).

## 2.3 Tags vs. facets

| | Tags | Facets |
|---|---|---|
| Purpose | "What is this related to?" | Typed attributes you can filter on |
| Values | Concept ids or aliases (open, governed) | A fixed list of values per category |
| Used by | `kb_tag`, `kb_related`, graph browsing | `kb_match`, `kb_compare`, search filters |
| Example | `[event-driven, log-compaction, consensus/raft]` | `delivery: [at_least_once, exactly_once]` |

Shared facets (all categories): `delivery_model`, `license`, `maintenance`, `regions` (mainly for SaaS).
Category facets are defined in `vocab/facets/<domain>.yaml`, keyed by category path. A category inherits the facets of its ancestors, and `"*"` (in `_shared.yaml`) applies to every component. Examples: `messaging` defines `delivery`, `ordering`, `persistence`, `replay`, `protocols` for all messaging categories; `messaging/stream-log` adds `retention` and `coordination`; `payment/gateway` defines `payment_methods`, `integration`, `pricing_model`, `features`. Each facet declares `multi: true|false`: multi facets take a list, single facets a scalar.

## 2.4 Depth levels

How deep an entry goes is a **level each entry moves up through**, not a global setting:

| Level | Content | Produced by | Purpose |
|---|---|---|---|
| `stub` | Abstract, short definition, category, tags, official link | Automated triage (cheap) | Wide coverage of the long tail |
| `card` | The full decision card (templates below) | LLM batch, from curated sources | **Default** for anything important |
| `curated` | Card + "Field notes", reviewed by a human | Human + LLM | Core entries of the learning hub |

![Entry lifecycle: a candidate becomes a stub through LLM triage or is rejected; a stub is promoted to a card by importance times demand; a card becomes curated after human review; watchers keep cards updated.](images/entry-lifecycle.svg)

Entries move up a level based on importance score and on demand (see [04](04-ingestion-and-growth.md)). Search results always include the level, so agents know how much to trust an entry. A "full docs mirror" level is deliberately left out.

Word budgets are checked at build time: card components ~400–700 words, card concepts ~300–500 words.

## 2.5 Component template

```markdown
---
id: valkey
kind: component
level: card                     # stub | card | curated
reviewed: false
abstract: "BSD-licensed Linux Foundation fork of Redis 7.2; drop-in compatible in-memory KV store."
category: data/kv
aliases: []
tags: [in-memory, caching, replication, pub-sub]
facets:
  delivery_model: [self_hosted, managed]
  license: BSD-3-Clause
  maintenance: active
status:
  latest_version: "..."
  as_of: 2026-11-30
links:
  homepage: ...
  docs: ...
  changelog: ...
  repo: ...
  pricing: ...                  # SaaS / managed only
alternatives: [redis, dragonfly, keydb]
sources:
  - {url: ..., retrieved: 2026-11-30}
---
## What it is            <!-- 2–3 sentences -->
## Best fit / niches     <!-- bullets -->
## Avoid when            <!-- bullets -->
## Strengths             <!-- ≤5 bullets -->
## Weaknesses            <!-- ≤5 bullets -->
## Operational gotchas   <!-- what people learn in production -->
## Scale & cost model    <!-- rough limits, how pricing scales; facts dated -->
## Alternatives          <!-- - [[redis]]: choose when … -->
```

The **Alternatives** section, with one line per alternative saying "choose X instead when…", is the most valuable content in the KB. Vendor docs never provide it.

## 2.6 Concept template

```markdown
---
id: event-driven
kind: concept
concept_type: architecture-style  # principle | pattern | technique | architecture-style | framework | quality-attribute
level: card
abstract: "Components communicate by emitting and reacting to events rather than direct calls."
aliases: [EDA, event-driven architecture]   # aliases are unique across all concepts
category: architecture-style                # folder under kb/concepts/, like components
related:
  requires: [idempotency, eventual-consistency]
  often-with: [outbox, saga, cqrs]
  contrasts: [request-response]
---
## Definition
## Problem it solves
## Trade-offs
## Pitfalls & misconceptions
## Where it shows up           <!-- mostly generated from incoming tags -->
## Learn more                  <!-- curated external resources: papers, books, articles -->
```

Concepts point to the best existing learning resources rather than trying to replace them.

## 2.7 Obsidian compatibility

- Frontmatter `tags:` and body `[[wikilinks]]` use Obsidian syntax, so `kb/` opens directly as a vault (graph view, tag pane and backlinks with nothing extra to build).
- Nested tags (`#distributed/consensus`) match the concept tree.
- Wikilinks resolve by id. The validator rejects broken links.

## 2.8 Validation rules (enforced by `kbcore` on every build)

- Frontmatter matches the Pydantic model for its `kind`.
- `id` is unique. The file path matches `category`.
- Every tag resolves to a concept id or alias.
- Every facet key and value is allowed for the category.
- Every `[[link]]` and `alternatives` id exists.
- Required sections are present for the entry's level. Section word budgets are respected.
- `as_of` is present on changeable facts.

## 2.9 Concept grounding (D31)

Concepts are the shared vocabulary that every tag resolves to, so the pool must not drift into invented or idiosyncratic terms. **Every concept is grounded in established literature:**

- `kb/vocab/concept-sources.yaml` lists **anchor catalogs**: free, well-known references such as the System Design Primer, the microservices.io pattern language, Patterns of Distributed Systems, Enterprise Integration Patterns, Fowler's EAA catalog, Azure cloud design patterns and the Google SRE books. Each has a licence and a usage mode:
  - `adaptable`: openly licensed text;
  - `reference`: we store only the item name and URL, never text;
  - `discovery`: link lists used only to find candidates.
- Each concept lists where it appears:
  ```yaml
  grounding:
    - {source: microservices-io, item: "Transactional outbox", url: https://microservices.io/patterns/data/transactional-outbox.html}
    - {standard: "RFC 9110 §9.2.2", url: https://datatracker.ietf.org/doc/html/rfc9110#section-9.2.2}
  ```
- A grounding entry is one of three kinds:
  - `source`: an item in an anchor catalog;
  - `standard`: a primary standard, e.g. an IETF RFC or a PCI SSC document;
  - `ref`: a primary practitioner source, e.g. the canonical implementation's docs.
- **Rules** (enforced by the validator):
  - every concept needs **≥ 1 `source` or `standard`**: this is what anchors it to established literature;
  - a `card` also needs **≥ 2 entries from different publishers** (a `ref` can be the second).
  - A concept without grounding is allowed only with maintainer approval and is marked `grounded: false`. Typical cases: business or regional concepts such as payment reconciliation.
- Each grounding item's name is added to the concept's aliases when it isn't one already, so retrieval learns the literature's names.
- Concept categories (taxonomy) are checked against the sections of the anchor catalogs that cover them (`covers`).

