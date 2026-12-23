---
id: istio
kind: component
level: stub
reviewed: false
category: networking/service-mesh
abstract: Istio is an open-source service mesh that layers transparently onto distributed applications
  to secure, connect, and monitor services.
tags:
- microservices
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://istio.io/
  repo: https://github.com/istio/istio
---

## What it is

Istio is an open-source service mesh designed to manage traffic flow, enforce security policies, and collect telemetry across microservices. It typically operates by injecting sidecar proxies or utilizing ambient proxies alongside application containers, managed through a centralized control plane. It is commonly used in cloud-native environments to handle service-to-service communication, traffic routing, and mutual TLS authentication without requiring application code changes.
