---
id: microservices
kind: concept
concept_type: architecture-style
level: stub
reviewed: true
category: architecture-style
abstract: A system built from small, independently deployable services that each own their data.
aliases:
- microservice architecture
- microservice
related:
  often-with:
  - event-driven
  - saga
  - outbox
grounding:
- source: microservices-io
  item: Microservice architecture
  url: https://microservices.io/patterns/microservices.html
- source: system-design-primer
  item: Microservices
  url: https://github.com/donnemartin/system-design-primer#microservices
---

## Definition

Each service has its own codebase, deployment and database, and talks to others over the network (synchronously or with events). The benefit is independent delivery and scaling per service; the cost is distributed-systems complexity: network failures, data consistency across services, and operational overhead.
