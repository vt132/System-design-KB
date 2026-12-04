---
id: mvcc
kind: concept
concept_type: technique
level: stub
reviewed: true
category: data
abstract: The database keeps several versions of a row so readers see a consistent snapshot without blocking writers.
aliases:
- multi-version concurrency control
- multiversion concurrency control
related:
  often-with:
  - acid-transactions
grounding:
- source: patterns-of-distributed-systems
  item: Versioned Value
  url: https://martinfowler.com/articles/patterns-of-distributed-systems/versioned-value.html
- ref: 'PostgreSQL documentation: Concurrency Control (MVCC)'
  url: https://www.postgresql.org/docs/current/mvcc.html
---

## Definition

Each transaction reads the versions that were committed when its snapshot was taken. Old versions must be cleaned up later (e.g. vacuum or purge), which becomes an operational concern under heavy update load.
