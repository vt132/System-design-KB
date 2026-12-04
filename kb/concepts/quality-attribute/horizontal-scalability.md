---
id: horizontal-scalability
kind: concept
concept_type: quality-attribute
level: stub
reviewed: true
category: quality-attribute
abstract: Handling more load by adding machines rather than making one machine bigger.
aliases:
- scale out
- scale-out
- horizontal scaling
related:
  often-with:
  - partitioning
grounding:
- source: system-design-primer
  item: Horizontal scaling
  url: https://github.com/donnemartin/system-design-primer#horizontal-scaling
---

## Definition

Stateless services scale out easily behind a load balancer; stateful systems need partitioning and replication to do so. Scaling up (a bigger machine) is simpler but has a ceiling.
