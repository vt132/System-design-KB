---
id: cap-theorem
kind: concept
concept_type: principle
level: stub
reviewed: true
category: distributed
abstract: During a network partition, a replicated data store must choose between consistency (linearizability) and availability.
aliases:
- CAP
- Brewer's theorem
related:
  often-with:
  - eventual-consistency
  - consensus
grounding:
- source: system-design-primer
  item: CAP theorem
  url: https://github.com/donnemartin/system-design-primer#cap-theorem
---

## Definition

CAP only describes behaviour during partitions; when the network is healthy, the trade-off is mostly between latency and consistency. It is a coarse model; real systems offer a range of consistency levels.
