---
id: saga
kind: concept
concept_type: pattern
level: stub
reviewed: true
category: pattern
abstract: A sequence of local transactions across services, with compensating actions that undo completed steps when a later step fails.
aliases:
- saga pattern
- long-running transaction
related:
  requires:
  - idempotency
  often-with:
  - outbox
  - event-driven
grounding:
- source: microservices-io
  item: Saga
  url: https://microservices.io/patterns/data/saga.html
- source: azure-cloud-design-patterns
  item: Saga
  url: https://learn.microsoft.com/en-us/azure/architecture/patterns/saga
---

## Definition

A saga replaces a distributed (two-phase) transaction. Each step commits locally and triggers the next step, either through a central orchestrator or through events (choreography). Compensations are business-level undo actions, so intermediate states are visible to other transactions.
