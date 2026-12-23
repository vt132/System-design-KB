---
id: fission
kind: component
level: stub
reviewed: false
category: compute/serverless
abstract: Fission is an open-source, Kubernetes-native serverless framework used to deploy and execute
  functions triggered by various events.
tags:
- microservices
- horizontal-scalability
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://fission.io/
  repo: https://github.com/fission/fission
---

## What it is

Fission is an open-source serverless framework designed for Kubernetes that abstracts away infrastructure management, allowing developers to deploy code without managing containers directly. It maintains a pool of warm containers to achieve fast cold-start latencies and automatically scales functions up or down based on demand. Fission is typically used to build event-driven microservices and serverless applications natively within existing Kubernetes clusters.
