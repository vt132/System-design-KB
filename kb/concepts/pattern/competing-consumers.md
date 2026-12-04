---
id: competing-consumers
kind: concept
concept_type: pattern
level: stub
reviewed: true
category: pattern
abstract: Several consumers read from one queue so each message is processed by only one of them, spreading the load.
aliases:
- work queue
- worker queue
- consumer group
- queue group
related:
  requires:
  - idempotency
  often-with:
  - dead-letter-queue
  contrasts:
  - pub-sub
grounding:
- source: enterprise-integration-patterns
  item: Competing Consumers
  url: https://www.enterpriseintegrationpatterns.com/patterns/messaging/CompetingConsumers.html
- source: azure-cloud-design-patterns
  item: Competing Consumers
  url: https://learn.microsoft.com/en-us/azure/architecture/patterns/competing-consumers
---

## Definition

Adding consumers increases throughput. Because a consumer can crash after doing the work but before acknowledging it, messages may be delivered more than once, so handlers must be idempotent. Ordering across consumers is usually lost.
