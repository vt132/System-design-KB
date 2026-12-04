---
id: outbox
kind: concept
concept_type: pattern
level: card
reviewed: true
category: pattern
abstract: Write the business change and the event to publish in the same database transaction, then relay the event to the broker separately.
aliases:
- transactional outbox
- outbox pattern
related:
  requires:
  - acid-transactions
  - idempotency
  often-with:
  - event-driven
  - change-data-capture
  - saga
links:
  microservices_io_outbox: https://microservices.io/patterns/data/transactional-outbox.html
  debezium_outbox_router: https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html
sources:
- url: https://microservices.io/patterns/data/transactional-outbox.html
  retrieved: 2026-12-04
- url: https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html
  retrieved: 2026-12-04
grounding:
- source: microservices-io
  item: Transactional outbox
  url: https://microservices.io/patterns/data/transactional-outbox.html
- ref: 'Debezium: Outbox Event Router'
  url: https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html
---

## Definition

A service that must both update its database and publish an event inserts the event into an `outbox` table **in the same local transaction** as the business change. A separate relay reads the outbox and publishes the events to a broker or stream log, then marks them as sent. The event is published only if the business change committed.

## Problem it solves

The **dual-write problem**: writing to the database and to a broker in two separate steps can't be atomic. If the service crashes between the two writes, either the event is lost (the database committed, the publish never happened) or a phantom event is sent (published, but the transaction rolled back). The outbox turns two writes into one local [[acid-transactions|ACID transaction]].

## Trade-offs

- **At-least-once publishing:** the relay can crash after publishing but before marking the row as sent, so the event goes out again. Consumers must deduplicate, for example by event id ([[idempotency]]).
- **Extra latency:** events reach consumers after the relay's polling interval or log-tailing delay, not instantly.
- **Two relay styles:**
  - **Polling publisher:** a job queries unsent rows. Simple, but it adds query load, and you have to handle ordering and locking yourself.
  - **Log tailing / [[change-data-capture]]:** tools such as Debezium read the database log and route outbox rows to topics. Lower load and preserves commit order, but it's another system to run.
- **Housekeeping:** published rows must be deleted or archived, or the table grows without limit.

## Pitfalls & misconceptions

- **"The outbox gives exactly-once delivery."** It doesn't: it guarantees events are never lost or invented, but duplicates are still possible.
- **Ordering:** order is only preserved if the relay publishes in commit order and routes each aggregate (e.g. each order id) to the same partition or queue.
- **Publishing from inside the transaction** (calling the broker before commit) reintroduces the dual-write problem.
- **Event schema:** outbox payloads are a public contract. Version them like any API.

## Where it shows up

Microservices that emit domain events ([[microservices]], [[event-driven]]), steps in a [[saga]], and integration with stream logs such as [[kafka]] or [[redpanda]] through CDC from [[postgres]] or [[mysql]].

## Learn more

- Chris Richardson, *Pattern: Transactional outbox* (microservices.io): the canonical description and related patterns (`links.microservices_io_outbox`).
- Debezium, *Outbox Event Router*: how to implement the log-tailing relay with CDC (`links.debezium_outbox_router`).
