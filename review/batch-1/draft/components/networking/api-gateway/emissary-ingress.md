---
id: emissary-ingress
kind: component
level: stub
reviewed: false
category: networking/api-gateway
abstract: Emissary-Ingress is an open-source, Kubernetes-native API gateway and Layer 7 load balancer
  built on top of the Envoy proxy.
tags:
- microservices
- rate-limiting
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://emissary-ingress.dev/
  repo: https://github.com/emissary-ingress/emissary
---

## What it is

Emissary-Ingress is a Kubernetes-native API gateway and Layer 7 load balancer designed to manage ingress traffic for microservices architectures. Built on top of the Envoy proxy, it leverages Kubernetes Custom Resource Definitions (CRDs) for declarative configuration and integrates natively with Kubernetes for scalability and resiliency. It is commonly used to handle routing, authentication, rate limiting, TLS termination, and observability for cloud-native applications.
