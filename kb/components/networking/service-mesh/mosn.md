---
id: mosn
kind: component
level: stub
reviewed: true
category: networking/service-mesh
abstract: Network proxy written in Go, used as a service mesh data plane, layer 4/7 load balancer or API gateway.
facets:
  delivery_model:
  - self_hosted
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://mosn.io
  repo: https://github.com/mosn/mosn
sources:
- url: https://raw.githubusercontent.com/mosn/mosn/HEAD/README.md
  retrieved: 2026-12-23
- url: https://raw.githubusercontent.com/mosn/mosn/HEAD/LICENSE
  retrieved: 2026-12-23
---

## What it is

MOSN (Modular Open Smart Network) is a proxy released by Ant Group. With Istio it can act as the data plane of a service mesh, although its README covers only Istio 1.10; on its own it can serve as a layer 4 or layer 7 load balancer, an API gateway or an ingress. It handles TCP, UDP, HTTP/1.1, HTTP/2 and gRPC, supports custom protocols through an extension framework, and provides retries, circuit breaking and health checks.
