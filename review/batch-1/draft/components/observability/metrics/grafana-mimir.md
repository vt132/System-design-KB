---
id: grafana-mimir
kind: component
level: stub
reviewed: false
category: observability/metrics
abstract: Grafana Mimir is a scalable, high-performance long-term storage database for Prometheus metrics.
tags:
- horizontal-scalability
- availability
- durability
facets:
  license:
  - AGPL-3.0-only
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://grafana.com/oss/mimir/
  repo: https://github.com/grafana/mimir
---

## What it is

Grafana Mimir is a horizontally scalable, highly available time-series database designed to store and query Prometheus metrics at a massive scale. It offloads long-term data persistence to cost-effective object storage while offering multi-tenancy, fast query execution, and high availability. It is typically deployed in cloud-native environments to aggregate metrics from multiple Prometheus instances into a centralized global view.
