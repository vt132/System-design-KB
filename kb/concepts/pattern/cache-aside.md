---
id: cache-aside
kind: concept
concept_type: pattern
level: stub
reviewed: true
category: pattern
abstract: The application reads from the cache first and, on a miss, loads from the database and stores the result in the cache.
aliases:
- lazy-loading cache
- look-aside cache
- caching
related:
  often-with:
  - eventual-consistency
grounding:
- source: azure-cloud-design-patterns
  item: Cache-Aside
  url: https://learn.microsoft.com/en-us/azure/architecture/patterns/cache-aside
- source: system-design-primer
  item: Cache-aside
  url: https://github.com/donnemartin/system-design-primer#cache-aside
---

## Definition

Only requested data is cached, and the database stays the source of truth. The main risks are stale data (choose TTLs and invalidation carefully) and load spikes when popular keys expire at once (cache stampede).
