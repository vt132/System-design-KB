---
id: metallb
kind: component
level: stub
reviewed: false
category: compute/container-orchestration
abstract: MetalLB is a load-balancer implementation for bare metal Kubernetes clusters that uses standard
  routing protocols.
tags:
- horizontal-scalability
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://metallb.universe.tf
  repo: https://github.com/metallb/metallb
---

## What it is

MetalLB is a load-balancer implementation designed specifically for bare metal Kubernetes clusters. It allows users to create Kubernetes services of type LoadBalancer on clusters that do not run on a cloud provider, integrating with standard routing protocols to assign external IP addresses to services. It is typically used by operators of on-premise or bare-metal Kubernetes environments to enable external access.
