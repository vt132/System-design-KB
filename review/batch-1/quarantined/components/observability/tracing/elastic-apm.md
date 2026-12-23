---
id: elastic-apm
kind: component
level: stub
reviewed: false
category: observability/tracing
abstract: Elastic APM is a system for monitoring application performance and collecting distributed traces,
  typically storing data in Elasticsearch.
facets:
  maintenance: active
links:
  homepage: https://www.elastic.co/observability/application-performance-monitoring
  repo: https://github.com/elastic/apm-server
---

## What it is

Elastic APM collects performance metrics and distributed traces from applications through dedicated agents. It processes and transforms this telemetry data using an APM server component before sending it to Elasticsearch for indexing and visualization. It is typically used by development and operations teams to monitor application health, debug performance bottlenecks, and trace requests across microservices.
