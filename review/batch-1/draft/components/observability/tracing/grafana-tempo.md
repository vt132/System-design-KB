---
id: grafana-tempo
kind: component
level: stub
reviewed: false
category: observability/tracing
abstract: Grafana Tempo is an open-source, high-scale distributed tracing backend that stores and queries
  trace data using cost-effective object storage.
facets:
  license:
  - AGPL-3.0-only
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://grafana.com/oss/tempo/
  repo: https://github.com/grafana/tempo
---

## What it is

Grafana Tempo is an open-source distributed tracing backend designed to ingest, store, and query trace data at scale. It integrates closely with object storage systems like S3, GCS, or Azure Blob Storage, making it a cost-effective storage solution for large volumes of tracing telemetry. Tempo is compatible with standard tracing protocols such as Jaeger, Zipkin, and OpenTelemetry, and it provides deep integration with visualization tools like Grafana.
