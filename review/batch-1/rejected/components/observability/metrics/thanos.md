---
id: thanos
kind: component
level: stub
reviewed: false
category: observability/metrics
abstract: Thanos is a set of components that provides a global query view and unlimited retention for
  Prometheus metrics.
tags:
- horizontal-scalability
links:
  homepage: https://thanos.io
  repo: https://github.com/thanos-io/thanos
---

## What it is

Thanos is an open-source observability component designed to seamlessly scale Prometheus deployments. It integrates with existing Prometheus setups to provide a global query view across multiple clusters, handle deduplication for high-availability pairs, and store historical metric data efficiently in object storage. It is typically used in cloud-native environments to achieve long-term metric retention and fault-tolerant querying.
