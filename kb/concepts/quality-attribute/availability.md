---
id: availability
kind: concept
concept_type: quality-attribute
level: stub
reviewed: true
category: quality-attribute
abstract: The share of time a system works correctly for its users, usually stated as a percentage (e.g. 99.9%).
aliases:
- high availability
- HA
- uptime
related:
  often-with:
  - replication
grounding:
- source: system-design-primer
  item: Availability patterns
  url: https://github.com/donnemartin/system-design-primer#availability-patterns
- source: google-sre-books
  item: Embracing Risk (SRE book)
  url: https://sre.google/sre-book/embracing-risk/
---

## Definition

Availability comes from removing single points of failure (redundancy, replication, failover) and from limiting the blast radius of failures. Each additional 'nine' costs much more than the last.
