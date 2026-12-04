---
id: idempotency
kind: concept
concept_type: principle
level: stub
reviewed: true
category: distributed
abstract: Doing an operation twice has the same effect as doing it once.
aliases: [idempotency key, idempotent]
grounding:
  - {standard: "RFC 9110 9.2.2", url: "https://datatracker.ietf.org/doc/html/rfc9110#section-9.2.2"}
---

## Definition

Retries are safe when operations are idempotent.
