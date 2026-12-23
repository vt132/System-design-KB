---
id: zipkin
kind: component
level: stub
reviewed: false
category: observability/tracing
abstract: Zipkin is a distributed tracing system used to gather timing data and troubleshoot latency problems
  in service architectures.
tags:
- microservices
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://zipkin.io/
  repo: https://github.com/openzipkin/zipkin
---

## What it is

Zipkin is a distributed tracing system designed to collect, store, and query timing data for requests moving through distributed service architectures. Applications are instrumented to report trace data to a Zipkin server, which provides a UI for analyzing latency, failure paths, and service dependencies. It is commonly used in microservices environments to diagnose performance bottlenecks and trace execution paths.
