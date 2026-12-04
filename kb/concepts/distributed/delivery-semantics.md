---
id: delivery-semantics
kind: concept
concept_type: principle
level: stub
reviewed: true
category: distributed
abstract: 'The guarantee a messaging system gives about how many times a message is delivered: at most once, at least once, or effectively exactly once.'
aliases:
- delivery guarantees
- at-least-once
- at-most-once
- exactly-once
- exactly-once semantics
- EOS
related:
  often-with:
  - idempotency
grounding:
- source: enterprise-integration-patterns
  item: Guaranteed Delivery
  url: https://www.enterpriseintegrationpatterns.com/patterns/messaging/GuaranteedMessaging.html
- ref: 'Apache Kafka documentation: message delivery semantics'
  url: https://kafka.apache.org/documentation/#semantics
---

## Definition

Across a network you can't get exactly-once delivery in general; systems offer at-least-once plus deduplication, or 'exactly-once' within the boundary of one system (e.g. transactions). Check each product's precise definition.
