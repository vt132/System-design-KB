---
id: cilium
kind: component
level: stub
reviewed: false
category: networking/service-mesh
abstract: eBPF-based networking, network policy and observability for Kubernetes, with load balancing and service
  mesh features.
facets:
  delivery_model:
  - self_hosted
  license:
  - Apache-2.0
  - GPL-2.0-only
  - BSD-2-Clause
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://cilium.io/
  repo: https://github.com/cilium/cilium
sources:
- url: https://raw.githubusercontent.com/cilium/cilium/HEAD/README.rst
  retrieved: 2026-12-23
---

## What it is

Cilium connects and secures workloads by running eBPF programs inside the Linux kernel. It provides pod networking across one or more clusters, enforces policies from layer 3 to layer 7 based on workload identity instead of IP address, and can replace kube-proxy for load balancing. It also covers ingress and egress gateways, service mesh and traffic visibility. The user-space code is Apache-2.0; the BPF templates are offered under GPL-2.0 or BSD-2-Clause.
