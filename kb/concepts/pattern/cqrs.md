---
id: cqrs
kind: concept
concept_type: pattern
level: stub
reviewed: true
category: pattern
abstract: Use separate models for writes (commands) and reads (queries); read models are often updated asynchronously.
aliases:
- command query responsibility segregation
- command-query separation
related:
  often-with:
  - event-sourcing
  - event-driven
  - eventual-consistency
grounding:
- source: microservices-io
  item: CQRS
  url: https://microservices.io/patterns/data/cqrs.html
- source: azure-cloud-design-patterns
  item: CQRS
  url: https://learn.microsoft.com/en-us/azure/architecture/patterns/cqrs
---

## Definition

Write-side models enforce business rules; read-side models are shaped for queries, possibly in different stores. It helps when read and write workloads differ greatly, at the cost of more moving parts and, if updates are asynchronous, stale reads.
