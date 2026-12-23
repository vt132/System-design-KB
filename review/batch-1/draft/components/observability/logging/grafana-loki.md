---
id: grafana-loki
kind: component
level: stub
reviewed: false
category: observability/logging
abstract: Grafana Loki is a horizontally scalable, highly available log aggregation system designed to
  store and query logs efficiently using a label-based indexing approach.
tags:
- horizontal-scalability
facets:
  license:
  - AGPL-3.0-only
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://grafana.com/oss/loki
  repo: https://github.com/grafana/loki
---

## What it is

Grafana Loki is a log aggregation system inspired by Prometheus. Instead of indexing the full text of every log message, Loki indexes only metadata and labels, storing compressed log streams separately. This design makes it significantly cheaper to operate and simpler to scale compared to traditional full-text search logging engines. It is typically used in cloud-native environments alongside Grafana for visualizing and querying system logs.
