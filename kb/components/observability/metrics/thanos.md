---
id: thanos
kind: component
level: stub
reviewed: false
category: observability/metrics
abstract: Components that add long-term storage, a global query view and high availability to Prometheus.
facets:
  delivery_model:
  - self_hosted
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://thanos.io
  repo: https://github.com/thanos-io/thanos
sources:
- url: https://raw.githubusercontent.com/thanos-io/thanos/HEAD/README.md
  retrieved: 2026-12-23
- url: https://raw.githubusercontent.com/thanos-io/thanos/HEAD/LICENSE
  retrieved: 2026-12-23
---

## What it is

Thanos extends existing Prometheus servers instead of replacing them. It keeps historical metrics in object storage, answers queries across all connected Prometheus instances, and removes duplicates from high-availability pairs. Older data can be downsampled to keep long-range queries fast. It is a CNCF incubating project.
