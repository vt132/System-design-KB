---
id: webhooks
kind: concept
concept_type: pattern
level: stub
reviewed: true
category: pattern
abstract: A provider calls an HTTP endpoint you register to notify you of events.
aliases:
- webhook
- HTTP callback
related:
  requires:
  - idempotency
  often-with:
  - reconciliation
grounding:
- standard: Standard Webhooks specification
  url: https://www.standardwebhooks.com/
---

## Definition

Webhooks push events instead of making you poll. Providers typically retry failed deliveries, so the same event can arrive more than once and out of order; receivers should verify signatures, respond fast, process asynchronously and deduplicate by event id.
