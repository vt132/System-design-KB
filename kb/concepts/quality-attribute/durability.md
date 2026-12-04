---
id: durability
kind: concept
concept_type: quality-attribute
level: stub
reviewed: true
category: quality-attribute
abstract: Once a write is acknowledged, it is not lost, even if machines crash.
aliases:
- data durability
related:
  often-with:
  - write-ahead-log
  - replication
grounding:
- source: google-sre-books
  item: Data Integrity (SRE book)
  url: https://sre.google/sre-book/data-integrity/
- source: patterns-of-distributed-systems
  item: Write-Ahead Log
  url: https://martinfowler.com/articles/patterns-of-distributed-systems/write-ahead-log.html
---

## Definition

Durability depends on when the system acknowledges a write: after it is in memory, after it is flushed to local disk, or after it is copied to other nodes. Faster acknowledgement modes trade durability for latency.
