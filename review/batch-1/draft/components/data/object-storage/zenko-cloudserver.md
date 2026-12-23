---
id: zenko-cloudserver
kind: component
level: stub
reviewed: false
category: data/object-storage
abstract: Zenko CloudServer is an open-source Amazon S3-compatible object storage server used for local
  development, testing, and multi-cloud storage abstraction.
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://www.zenko.io/cloudserver
  repo: https://github.com/scality/cloudserver
---

## What it is

Zenko CloudServer is an open-source, Amazon S3-compatible object storage server that provides a unified S3 API interface. It abstracts various underlying storage backends, allowing developers to run an S3-compatible service locally for testing and continuous integration, or to bridge multiple cloud and on-premise storage targets. It is typically used for local development against an S3 API or as a lightweight object storage layer.
