---
id: kmesh
kind: component
level: stub
reviewed: false
category: networking/service-mesh
abstract: Kmesh is a high-performance, sidecarless service mesh data plane based on eBPF and the Linux
  kernel, used for managing traffic, security, and monitoring in cloud-native applications.
tags:
- microservices
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://kmesh.net
  repo: https://github.com/kmesh-net/kmesh
---

## What it is

Kmesh is a service mesh data plane that leverages eBPF and programmable kernel techniques to handle traffic routing and security directly at the node level. By sinking Layer 4 and simple Layer 7 traffic management into the kernel, it eliminates the need for traditional sidecar proxies, reducing latency and resource consumption. It is typically deployed in Kubernetes clusters to provide low-overhead service-to-service communication.
