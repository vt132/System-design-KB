---
id: cortex
kind: component
level: stub
reviewed: false
category: observability/metrics
abstract: Cortex is a horizontally scalable and highly available long-term storage and query engine for
  Prometheus metrics.
tags:
- horizontal-scalability
- availability
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://cortexmetrics.io/
  repo: https://github.com/cortexproject/cortex
---

## What it is

Cortex is a distributed system that provides horizontally scalable, highly available, and multi-tenant long-term storage for Prometheus and OpenTelemetry metrics. It works by ingesting metrics from multiple sources, sharding and replicating data across a cluster, and storing chunks in object storage backends such as Amazon S3. It is typically used by large organizations to aggregate metrics from massive, multi-tenant Kubernetes and microservices deployments into a centralized monitoring architecture.
