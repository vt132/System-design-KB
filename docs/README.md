# System Design KB: Architecture Docs

These documents record the initial architecture of the System Design KB. They were written before any code. They say what the system is and why it is built this way. When the code and these docs disagree, update whichever one is wrong. Don't leave the conflict in place.

## What this project is

The System Design KB is a public knowledge base of software system components (databases, brokers, gateways, third-party services…) and the core concepts behind them (patterns, principles, frameworks). It has two jobs:

1. **A learning hub for people.** Plain Markdown that opens directly as an Obsidian vault.
2. **A lookup service for AI agents.** It is served over MCP, REST and static files. Search is deterministic and needs no embeddings or vector database.

An automated pipeline grows the KB and keeps it current, using LLM calls only where judgment is needed. The total LLM budget is about **$10/month**.

## Documents

| # | Document | Covers |
|---|---|---|
| 01 | [Vision & scope](01-vision-and-scope.md) | Goals, non-goals, what counts as a component, design principles |
| 02 | [Knowledge model](02-knowledge-model.md) | Taxonomy, entries, concepts as tags, facets, depth levels, templates |
| 03 | [Retrieval & serving](03-retrieval-and-serving.md) | Vectorless search, MCP tool surface, protocols |
| 04 | [Ingestion & growth](04-ingestion-and-growth.md) | Bootstrap strategy, candidate pipeline, self-growth loop, guardrails |
| 05 | [System architecture](05-system-architecture.md) | Python packages, build pipeline, stack, operations, budget |
| 06 | [Licensing & governance](06-licensing-and-governance.md) | Licenses, how sources may be used, contribution and inclusion policy |
| 07 | [Decisions log](07-decisions.md) | Decisions made so far, plus open questions |
| 08 | [Threat model & KB poisoning](08-threat-model-and-poisoning.md) | Injection, lookalikes, fake popularity, demand manipulation; defence layers L1–L9 |
| 09 | [Quality metrics & evaluation](09-quality-metrics.md) | Headline and supporting metrics, golden sets, eval cadence, feedback loop |
| 10 | [Implementation plan](10-implementation-plan.md) | Milestones M0–M8, task breakdown with exit checks, code layout, decisions needed while coding |

## Big picture

![System overview: sources feed the kbingest pipeline, which lands changes in kb/ through pull requests; kbcore builds the index; kbserver serves it to AI agents and people, and the demand log feeds growth back into ingestion.](images/architecture-overview.svg)

## Reading the diagrams

Every diagram uses the same colour key. **The fill colour shows who does the work.** This is the core cost idea of the design: LLM steps (amber) are the only ones that spend budget.

| Colour | Meaning |
|---|---|
| Blue | Deterministic code: no LLM, $0 |
| Amber | LLM call: Gemini, uses the monthly budget |
| Pink | Human step |
| Green | Data or stored artifact |
| Grey | External source |
| Purple | Consumer |

Dashed purple lines are feedback paths (usage driving growth).

All diagrams are generated from code in [diagrams/render.py](diagrams/render.py) and written to [images/](images/). Edit the script rather than the SVGs, then regenerate:

```bash
# needs the Graphviz `dot` binary + the `graphviz` Python package
#   conda install -c conda-forge graphviz python-graphviz
python docs/diagrams/render.py                 # all diagrams → docs/images/*.svg
python docs/diagrams/render.py --only growth-loop --png /tmp/preview
```

| Diagram | Used in |
|---|---|
| [architecture-overview](images/architecture-overview.svg) | this page |
| [knowledge-model](images/knowledge-model.svg), [entry-lifecycle](images/entry-lifecycle.svg) | [02](02-knowledge-model.md) |
| [query-paths](images/query-paths.svg) | [03](03-retrieval-and-serving.md) |
| [bootstrap-pipeline](images/bootstrap-pipeline.svg), [growth-loop](images/growth-loop.svg) | [04](04-ingestion-and-growth.md) |
| [build-deploy](images/build-deploy.svg) | [05](05-system-architecture.md) |
| [trust-boundaries](images/trust-boundaries.svg) | [08](08-threat-model-and-poisoning.md) |
| [eval-loop](images/eval-loop.svg) | [09](09-quality-metrics.md) |
| [roadmap](images/roadmap.svg) | [10](10-implementation-plan.md) |
