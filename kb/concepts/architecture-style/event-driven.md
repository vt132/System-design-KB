---
id: event-driven
kind: concept
concept_type: architecture-style
level: card
reviewed: true
category: architecture-style
abstract: Components communicate by emitting and reacting to events instead of calling each other directly.
aliases:
- EDA
- event-driven architecture
- event-based architecture
related:
  requires:
  - idempotency
  - eventual-consistency
  often-with:
  - outbox
  - saga
  - cqrs
  - pub-sub
  - change-data-capture
  contrasts:
  - request-response
links:
  fowler_event_driven: https://martinfowler.com/articles/201701-event-driven.html
  azure_event_driven_style: https://learn.microsoft.com/en-us/azure/architecture/guide/architecture-styles/event-driven
sources:
- url: https://martinfowler.com/articles/201701-event-driven.html
  retrieved: 2026-12-04
- url: https://learn.microsoft.com/en-us/azure/architecture/guide/architecture-styles/event-driven
  retrieved: 2026-12-04
grounding:
- source: azure-cloud-design-patterns
  item: Event-driven architecture style
  url: https://learn.microsoft.com/en-us/azure/architecture/guide/architecture-styles/event-driven
- source: enterprise-integration-patterns
  item: Event-Driven Consumer
  url: https://www.enterpriseintegrationpatterns.com/patterns/messaging/EventDrivenConsumer.html
- source: system-design-primer
  item: Asynchronism
  url: https://github.com/donnemartin/system-design-primer#asynchronism
- ref: 'Martin Fowler: What do you mean by "Event-Driven"?'
  url: https://martinfowler.com/articles/201701-event-driven.html
---

## Definition

In an event-driven architecture, a component announces that something happened ("OrderPlaced") by publishing an event, and any number of other components react to it. The publisher doesn't know who consumes the event, and it doesn't wait for them. Events are usually carried by a message broker or a stream log.

"Event-driven" covers several different patterns that are worth naming separately: event notification (a thin "something changed" message), event-carried state transfer (the event contains the data consumers need), event sourcing (events are the system of record) and CQRS.

## Problem it solves

- **Temporal coupling:** with request/response, a downstream outage or slowdown immediately hurts the caller. With events, producers keep working, and consumers catch up later.
- **Fan-out without changing the producer:** new consumers (search indexing, analytics, notifications) subscribe without touching the publishing service.
- **Absorbing load spikes:** a queue or log buffers bursts so consumers can process them at their own rate.

## Trade-offs

- **Eventual consistency:** read models and other services lag behind the source. UIs and APIs have to tolerate stale data, or route reads that need fresh data to the source.
- **Harder to follow:** the overall flow is spread across subscribers, so you need correlation ids, distributed tracing and an event catalogue to understand it.
- **Event contracts are public APIs:** changing an event schema affects unknown consumers. Plan for versioning and backwards-compatible changes.
- **More infrastructure:** a broker or log to run, monitor and secure.

## Pitfalls & misconceptions

- **Dual writes:** updating the database and then publishing the event in two separate steps loses or invents events when one step fails. Use the [[outbox]] pattern or [[change-data-capture]].
- **Assuming exactly-once:** most setups deliver at least once, so every consumer must be [[idempotency|idempotent]].
- **Assuming global ordering:** ordering usually holds only per partition, queue or key.
- **Hiding a request/response in events** ("command events" that expect an answer) adds latency and complexity without the decoupling benefit.
- **Without a dead-letter path**, one malformed event can stall a consumer indefinitely ([[dead-letter-queue]]).

## Where it shows up

Microservice integration ([[microservices]]), workflows across services ([[saga]]), read-model projections ([[cqrs]]), and data pipelines built on [[change-data-capture]]. It is typically carried by [[kafka]], [[redpanda]], [[rabbitmq]] or [[nats]].

## Learn more

- Martin Fowler, *What do you mean by "Event-Driven"?*: separates the four patterns above (`links.fowler_event_driven`).
- Microsoft Azure Architecture Center, *Event-driven architecture style*: when to use it, and its challenges (`links.azure_event_driven_style`).
