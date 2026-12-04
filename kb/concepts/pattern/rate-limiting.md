---
id: rate-limiting
kind: concept
concept_type: pattern
level: stub
reviewed: true
category: pattern
abstract: Cap how many requests a client may make in a time window to protect a service.
aliases:
- throttling
- rate limiter
- token bucket
grounding:
- source: azure-cloud-design-patterns
  item: Rate Limiting
  url: https://learn.microsoft.com/en-us/azure/architecture/patterns/rate-limiting-pattern
---

## Definition

Common algorithms are fixed window, sliding window and token bucket. Limits are enforced per client, key or IP, often with a shared counter store so every instance sees the same counts; rejected requests usually get HTTP 429.
