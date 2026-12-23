---
id: higress
kind: component
level: stub
reviewed: false
category: networking/api-gateway
abstract: Higress is a cloud-native API gateway built on Istio and Envoy, used for managing microservices
  traffic and AI model APIs.
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://higress.io
  repo: https://github.com/higress-group/higress
---

## What it is

Higress is a cloud-native API gateway built on Istio and Envoy that provides traffic management, security, and load balancing for microservices and AI workloads. It supports dynamic configuration without restarts and can be extended using Wasm plugins written in languages like Go, Rust, and JavaScript. It is typically deployed at the edge or between microservices to route, secure, and monitor HTTP, gRPC, and LLM API traffic.
