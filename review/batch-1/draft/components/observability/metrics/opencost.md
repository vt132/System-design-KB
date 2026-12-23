---
id: opencost
kind: component
level: stub
reviewed: false
category: observability/metrics
abstract: OpenCost is an open-source cost monitoring tool used to track and allocate Kubernetes and cloud
  infrastructure spend.
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://www.opencost.io/
  repo: https://github.com/opencost/opencost
---

## What it is

OpenCost provides real-time visibility into current and historical resource allocation and costs for Kubernetes environments and multi-cloud providers. It integrates with Prometheus and cloud billing APIs to measure CPU, memory, storage, and network usage, attributing costs down to individual pods, namespaces, and services. It is typically deployed as a Helm chart within Kubernetes clusters to monitor and optimize cloud expenditures.
