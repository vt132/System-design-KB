---
id: eventmesh
kind: component
level: stub
reviewed: false
category: messaging/broker
abstract: Apache EventMesh is a serverless event middleware for building distributed event-driven applications
  using CloudEvents and a decoupled runtime architecture.
tags:
- event-driven
- pub-sub
- horizontal-scalability
- delivery-semantics
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://eventmesh.apache.org/
  repo: https://github.com/apache/eventmesh
---

## What it is

Apache EventMesh is a serverless event middleware designed to decouple applications from underlying message queues by using a stateless runtime. It handles subscription management, offset tracking, and multiple delivery transports like WebSockets and HTTP while utilizing the message queue purely as an append-only write-ahead log. It is typically used to build scalable event-driven architectures with consistent delivery semantics across different storage backends.
