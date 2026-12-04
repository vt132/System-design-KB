---
id: eventual-consistency
kind: concept
concept_type: principle
level: stub
reviewed: true
category: distributed
abstract: If no new updates are made, all replicas eventually return the same value; reads in the meantime may be stale.
aliases:
- eventually consistent
- BASE
related:
  contrasts:
  - acid-transactions
grounding:
- source: system-design-primer
  item: Eventual consistency
  url: https://github.com/donnemartin/system-design-primer#eventual-consistency
---

## Definition

It is the usual guarantee of asynchronous replication and of systems that update read models from events. Applications must tolerate stale reads, or use techniques such as read-your-writes routing for the cases that need fresh data.
