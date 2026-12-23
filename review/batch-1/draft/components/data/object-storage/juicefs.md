---
id: juicefs
kind: component
level: stub
reviewed: false
category: data/object-storage
abstract: JuiceFS is a distributed POSIX file system built on top of object storage and separate metadata
  engines for cloud-native environments.
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://juicefs.com/
  repo: https://github.com/juicedata/juicefs
---

## What it is

JuiceFS is a distributed file system designed for cloud-native environments that decouples data storage from metadata management. It persists actual file data in object storage while storing file system metadata in database engines like Redis or MySQL. It provides POSIX, Hadoop, and S3-compatible interfaces, allowing massive cloud storage to be accessed like a local file system.
