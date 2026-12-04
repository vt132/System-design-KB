---
id: replication
kind: concept
concept_type: technique
level: stub
reviewed: true
category: distributed
abstract: Keeping copies of the same data on several nodes for availability, durability and read scaling.
aliases:
- replica
- read replica
- primary-replica
- leader-follower
- Leader and Followers
- master-slave replication
related:
  often-with:
  - consensus
  - availability
  - durability
grounding:
- source: system-design-primer
  item: Replication
  url: https://github.com/donnemartin/system-design-primer#replication
- source: patterns-of-distributed-systems
  item: Leader and Followers
  url: https://martinfowler.com/articles/patterns-of-distributed-systems/leader-follower.html
---

## Definition

Replication can be synchronous (safer, slower writes) or asynchronous (faster, may lose recent writes on failover). Replicas that lag behind serve stale reads.
