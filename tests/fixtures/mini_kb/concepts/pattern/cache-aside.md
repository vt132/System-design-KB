---
id: cache-aside
kind: concept
concept_type: pattern
level: stub
reviewed: true
category: pattern
abstract: Read from the cache first and load from the database on a miss.
aliases: [lazy loading cache]
related:
  often-with: [idempotency]
grounding:
  - {source: catalog-a, item: Cache-Aside, url: "https://catalog-a.example/cache-aside"}
---

## Definition

The application checks the cache, and on a miss it loads the value from the database and stores it.
