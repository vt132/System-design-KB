---
id: numaflow
kind: component
level: stub
reviewed: false
category: compute/container-orchestration
abstract: Numaflow is a Kubernetes-native, serverless stream processing platform used for building real-time
  data pipelines.
tags:
- event-driven
- horizontal-scalability
- delivery-semantics
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://numaflow.numaproj.io/
  repo: https://github.com/numaproj/numaflow
---

## What it is

Numaflow is a Kubernetes-native stream processing platform that allows developers to run real-time data pipelines in a serverless manner. It decouples event sources and sinks from the processing logic, enabling independent auto-scaling for each step of a pipeline. Users can write processing logic in any programming language, and the system handles message delivery semantics, back-pressure, and resource scaling automatically.
