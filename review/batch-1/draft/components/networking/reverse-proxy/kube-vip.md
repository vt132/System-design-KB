---
id: kube-vip
kind: component
level: stub
reviewed: false
category: networking/reverse-proxy
abstract: kube-vip provides Kubernetes virtual IP and load-balancing for control planes and services in
  bare-metal and edge environments.
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://kube-vip.io
  repo: https://github.com/kube-vip/kube-vip
---

## What it is

Kube-vip is an open-source tool designed to provide high availability and load balancing for Kubernetes clusters deployed in bare-metal, edge, or virtualized environments. It manages virtual IP addresses and provides BGP or ARP-based routing for both the Kubernetes control plane and cluster services. It is typically used to enable highly available control planes without relying on external cloud load balancers.
