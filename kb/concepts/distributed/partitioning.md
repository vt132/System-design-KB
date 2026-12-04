---
id: partitioning
kind: concept
concept_type: technique
level: stub
reviewed: true
category: distributed
abstract: Splitting data across nodes by key so each node holds only part of it.
aliases:
- sharding
- shard
- horizontal partitioning
related:
  often-with:
  - replication
  - horizontal-scalability
grounding:
- source: azure-cloud-design-patterns
  item: Sharding
  url: https://learn.microsoft.com/en-us/azure/architecture/patterns/sharding
- source: system-design-primer
  item: Sharding
  url: https://github.com/donnemartin/system-design-primer#sharding
---

## Definition

Partitioning spreads storage and load beyond one machine. Choosing the partition key decides which operations stay on a single node; queries and transactions across partitions are slower or unsupported, and uneven keys create hot partitions.
