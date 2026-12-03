# 01: Vision & Scope

## Problem

System design decisions depend on knowing the available options for each component and the trade-offs between them. LLMs already know the textbook definitions. They are weak on:

- **Freshness.** License changes (e.g. Redis relicensing and the Valkey fork), deprecations (e.g. Kafka dropping ZooKeeper), maintenance status.
- **The decision layer.** When to pick X over Y, when *not* to use something, gotchas that only show up in production.
- **The long tail.** Niche, new, or regional technologies such as Vietnamese payment gateways.

## Goals

1. Keep a curated, growing library of **components** (concrete technologies and services) and **concepts** (patterns, principles, frameworks). Link them through a shared keyword and tag pool.
2. Serve that library to **any AI agent**, local or remote, with **deterministic, vectorless retrieval**: hierarchical navigation, keyword/tag lookup, full-text search and facet filters.
3. Make the library **readable by people** as a learning hub, with no extra tooling (Markdown + Obsidian).
4. **Grow and update automatically**, with minimal human work, within about **$10/month** of LLM spend.
5. Publish as a **public, openly licensed** resource.

## Non-goals

- **No embedding model or vector database.** Retrieval is lexical, structural and facet-based. Any intelligence on the query side comes from the calling agent.
- **No LLM calls at query time.** The serving layer only retrieves. The client agent writes the answer.
- **Not a mirror of vendor docs.** Entries are summaries in our own words that link out to official sources.
- **Not a ranking site or vendor marketing channel.** See the inclusion policy in [06](06-licensing-and-governance.md).

## What counts as a component (draft of `scope.md`)

> A component is a deployable or consumable building block of a software system: something an architect places in a design diagram and chooses between alternatives for.

| In scope | Out of scope (v1) |
|---|---|
| Datastores (SQL, KV, document, OLAP, search, vector, object) | General-purpose utility libraries (lodash, requests) |
| Messaging (brokers, stream logs, task queues) | End-user applications (Notion, Slack as a product) |
| Networking (gateways, proxies, service mesh, CDN, DNS) | Programming languages and frameworks, except where component-shaped |
| Compute/orchestration, workflow engines, schedulers | Hardware |
| Observability, identity/auth, secrets, config | |
| Third-party services (payment, SMS/OTP, eKYC, email, maps, shipping…) | |
| "Component-shaped" libraries: job queues, workflow engines, ORMs that define the data layer (decided: [D18](07-decisions.md)) | |

The final `scope.md` will include positive and negative examples. Every LLM triage prompt includes it.

## Design principles

1. **Markdown in git is the source of truth.** Everything else (SQLite index, `_index.md` files, `llms.txt`) is a build artifact and can be regenerated.
2. **Deterministic first, LLM last.** Fetching, removing duplicates, change detection, scoring, validation and retrieval are all plain code. The LLM is used only for synthesis and classification.
3. **Use a controlled vocabulary.** Tags must resolve to concept files. Facet values come from a fixed list per category. Anything new goes into a proposal queue.
4. **One entry per technology, many ways in.** Each entry has one home in the tree, many tags, and graph edges.
5. **Every claim has a source and a date.** Facts that change carry `as_of` dates. Sources are recorded per entry.
6. **Budget is a hard constraint.** Every LLM job has a token limit, and a local token ledger can stop the queue.
