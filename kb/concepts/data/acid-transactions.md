---
id: acid-transactions
kind: concept
concept_type: principle
level: stub
reviewed: true
category: data
abstract: 'Atomicity, consistency, isolation and durability: a group of changes commits completely or not at all, isolated from concurrent transactions.'
aliases:
- ACID
- transactions
- database transaction
related:
  contrasts:
  - eventual-consistency
grounding:
- source: system-design-primer
  item: Relational database management system (RDBMS)
  url: https://github.com/donnemartin/system-design-primer#relational-database-management-system-rdbms
- ref: 'PostgreSQL documentation: Transactions'
  url: https://www.postgresql.org/docs/current/tutorial-transactions.html
---

## Definition

How strong the isolation is depends on the level (read committed, repeatable read, snapshot, serializable), and each level permits different anomalies. Transactions are easy within one database and hard across several.
