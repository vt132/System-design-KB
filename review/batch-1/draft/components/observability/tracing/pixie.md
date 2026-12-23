---
id: pixie
kind: component
level: stub
reviewed: false
category: observability/tracing
abstract: Pixie is an open-source observability tool for Kubernetes that uses eBPF to automatically collect
  telemetry data locally within the cluster.
tags:
- microservices
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://px.dev
  repo: https://github.com/pixie-io/pixie
---

## What it is

Pixie is an open-source observability platform designed specifically for Kubernetes applications. It leverages eBPF (Extended Berkeley Packet Filter) technology to automatically capture telemetry data, including network metrics, application traffic, and resource usage, without requiring code changes. Pixie stores and queries this data locally within the cluster using an in-cluster edge compute architecture, making it suitable for real-time monitoring and debugging.
