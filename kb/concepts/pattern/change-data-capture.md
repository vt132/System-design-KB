---
id: change-data-capture
kind: concept
concept_type: pattern
level: stub
reviewed: true
category: pattern
abstract: Stream row-level changes from a database's internal log (e.g. WAL, binlog) to other systems.
aliases:
- CDC
- log-based CDC
- Transaction log tailing
related:
  requires:
  - write-ahead-log
  often-with:
  - outbox
  - event-driven
grounding:
- source: microservices-io
  item: Transaction log tailing
  url: https://microservices.io/patterns/data/transaction-log-tailing.html
- ref: Debezium documentation
  url: https://debezium.io/documentation/reference/stable/
---

## Definition

CDC reads committed changes from the database's replication or transaction log and publishes them, typically to a stream log. It avoids dual writes from application code and captures every change, but couples consumers to the table schema.
