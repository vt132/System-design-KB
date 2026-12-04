---
id: reconciliation
kind: concept
concept_type: pattern
level: stub
reviewed: false
category: pattern
abstract: Periodically compare your records with an external source of truth (bank, payment provider) and fix mismatches.
aliases:
- payment reconciliation
- ledger reconciliation
related:
  often-with:
  - webhooks
  - idempotency
grounding: []
grounded: false
---

## Definition

Notifications such as webhooks can be lost, delayed or duplicated, so systems that move money run scheduled jobs that compare their ledger with provider or bank reports and flag or repair differences. It is the safety net behind event-driven payment flows.
