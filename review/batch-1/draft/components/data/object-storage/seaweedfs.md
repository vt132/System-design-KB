---
id: seaweedfs
kind: component
level: stub
reviewed: false
category: data/object-storage
abstract: SeaweedFS is a fast, highly scalable distributed file system designed to store and serve billions
  of files with O(1) disk read complexity.
tags:
- horizontal-scalability
- replication
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://github.com/seaweedfs/seaweedfs
  repo: https://github.com/seaweedfs/seaweedfs
---

## What it is

SeaweedFS is a distributed file system and object storage solution that combines the principles of a key-value store and a traditional file system. It provides constant O(1) disk seek complexity for file reads by avoiding heavy metadata lookup overhead in the core storage layer. It is typically used for large-scale blob storage, serving S3-compatible APIs, acting as a high-performance cache for cloud storage, and supporting unified workloads across object storage and file systems.
