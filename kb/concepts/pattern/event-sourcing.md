---
id: event-sourcing
kind: concept
concept_type: pattern
level: stub
reviewed: true
category: pattern
abstract: Store state as an append-only sequence of events and derive current state by replaying them.
aliases:
- event store
- event-sourced
related:
  often-with:
  - cqrs
  - event-driven
grounding:
- source: microservices-io
  item: Event sourcing
  url: https://microservices.io/patterns/data/event-sourcing.html
- source: azure-cloud-design-patterns
  item: Event Sourcing
  url: https://learn.microsoft.com/en-us/azure/architecture/patterns/event-sourcing
---

## Definition

Instead of updating rows in place, every change is recorded as an immutable event. Current state is rebuilt from the events (often cached as snapshots or projections). It gives a full audit trail and time travel, but makes schema evolution and querying current state harder.
