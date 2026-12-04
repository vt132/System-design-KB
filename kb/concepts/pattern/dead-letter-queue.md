---
id: dead-letter-queue
kind: concept
concept_type: pattern
level: stub
reviewed: true
category: pattern
abstract: A separate queue that receives messages that repeatedly fail processing, so they don't block the main queue.
aliases:
- DLQ
- dead letter exchange
- poison message queue
- Dead Letter Channel
related:
  often-with:
  - competing-consumers
grounding:
- source: enterprise-integration-patterns
  item: Dead Letter Channel
  url: https://www.enterpriseintegrationpatterns.com/patterns/messaging/DeadLetterChannel.html
---

## Definition

After a number of failed attempts (or on expiry or rejection) a message is moved aside for inspection, alerting and manual or automated replay. Without one, a single bad ('poison') message can be retried forever and stall a queue.
