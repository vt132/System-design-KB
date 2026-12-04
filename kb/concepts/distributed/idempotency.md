---
id: idempotency
kind: concept
concept_type: principle
level: card
reviewed: true
category: distributed
abstract: Performing an operation more than once has the same effect as performing it once, which makes retries and redeliveries safe.
aliases:
- idempotent
- idempotency key
- idempotent consumer
- deduplication
- Idempotent Receiver
related:
  often-with:
  - delivery-semantics
  - webhooks
  - competing-consumers
  - outbox
  - reconciliation
links:
  rfc9110_idempotent_methods: https://datatracker.ietf.org/doc/html/rfc9110#section-9.2.2
  ietf_idempotency_key_draft: https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/
  stripe_idempotent_requests: https://docs.stripe.com/api/idempotent_requests
sources:
- url: https://datatracker.ietf.org/doc/html/rfc9110#section-9.2.2
  retrieved: 2026-12-04
- url: https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/
  retrieved: 2026-12-04
- url: https://docs.stripe.com/api/idempotent_requests
  retrieved: 2026-12-04
grounding:
- source: microservices-io
  item: Idempotent Consumer
  url: https://microservices.io/patterns/communication-style/idempotent-consumer.html
- source: enterprise-integration-patterns
  item: Idempotent Receiver
  url: https://www.enterpriseintegrationpatterns.com/patterns/messaging/IdempotentReceiver.html
- source: azure-cloud-design-patterns
  item: Idempotent Consumer
  url: https://learn.microsoft.com/en-us/azure/architecture/patterns/idempotent-consumer
- standard: RFC 9110 §9.2.2 Idempotent Methods
  url: https://datatracker.ietf.org/doc/html/rfc9110#section-9.2.2
---

## Definition

An operation is idempotent when applying it several times leaves the system in the same state as applying it once. "Set balance to 100" is idempotent; "add 10 to the balance" is not, unless each request carries a unique id that the server remembers.

In distributed systems, idempotency is what makes **retries** safe. Networks time out, consumers crash before acknowledging, and providers resend webhooks, so the same request or message will arrive more than once.

## Problem it solves

At-least-once delivery is the practical default for messaging, webhooks and client retries ([[delivery-semantics]]). Without idempotency, every retry risks a double charge, a duplicate order or a double-counted metric. Idempotency turns "at least once" into an effectively-once *outcome*.

## Trade-offs

- **State to keep:** deduplication needs a record of processed ids (in the database, or a cache with a time-to-live). How long you keep it decides how late a duplicate can arrive and still be caught.
- **Atomicity:** recording "id processed" and applying the change must happen in the same transaction. Otherwise a crash between the two breaks the guarantee.
- **Key scope:** keys must be unique per logical operation, and reusing a key with a different payload must be rejected.

## Pitfalls & misconceptions

- **"HTTP PUT/DELETE make my endpoint idempotent."** The HTTP specification *defines* those methods as idempotent, but your implementation still has to behave that way.
- **Check-then-act races:** two concurrent duplicates can both pass a "seen this id?" check. Use a unique constraint or an atomic insert.
- **Side effects outside the transaction:** emails, calls to other APIs and published events also need deduplication, or an [[outbox]].
- **Natural vs. generated keys:** prefer a business identifier (order id plus step) where one exists. Client-generated UUIDs work when the client reuses the same one on every retry.

## Where it shows up

- **Payment APIs:** [[stripe]] accepts an `Idempotency-Key` header on POST requests.
- **Receivers:** [[webhooks]] receivers, and [[competing-consumers]] on [[rabbitmq]], [[kafka]] or [[nats]].
- **Workflows:** [[saga]] steps, and [[reconciliation]] jobs.

## Learn more

- RFC 9110 §9.2.2, *Idempotent Methods*: the HTTP definition (`links.rfc9110_idempotent_methods`).
- IETF draft *The Idempotency-Key HTTP Header Field*: an active Internet-Draft, not yet an RFC (`links.ietf_idempotency_key_draft`).
- Stripe API reference, *Idempotent requests*: a widely copied production design (`links.stripe_idempotent_requests`).
