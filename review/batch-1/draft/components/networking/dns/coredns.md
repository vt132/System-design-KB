---
id: coredns
kind: component
level: stub
reviewed: false
category: networking/dns
abstract: CoreDNS is a flexible, plugin-based DNS server written in Go that is commonly used for service
  discovery in cloud-native environments.
tags:
- microservices
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://coredns.io/
  repo: https://github.com/coredns/coredns
---

## What it is

CoreDNS is a modular DNS server and forwarder that chains various plugins to handle different DNS functions. It can serve zone data, proxy queries, integrate with backends like Kubernetes and etcd, and provide metrics. It is typically used as the primary cluster DNS server in Kubernetes environments to enable service discovery and name resolution.
