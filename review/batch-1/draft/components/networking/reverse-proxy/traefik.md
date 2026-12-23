---
id: traefik
kind: component
level: stub
reviewed: false
category: networking/reverse-proxy
abstract: Traefik is a modern HTTP reverse proxy and load balancer that automatically configures itself
  by integrating with container orchestrators and service registries.
tags:
- microservices
- horizontal-scalability
facets:
  license:
  - MIT
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://traefik.io
  repo: https://github.com/traefik/traefik
---

## What it is

Traefik is a cloud-native HTTP reverse proxy and load balancer designed to make deploying and routing microservices easy. It automatically discovers backend services by listening to infrastructure providers like Docker, Kubernetes, and ECS, dynamically updating its routing configuration without requiring manual reloads. It is typically deployed at the edge of a containerized environment to route external traffic to internal services while providing features such as TLS termination, load balancing, and metrics.
