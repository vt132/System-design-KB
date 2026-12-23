---
id: foundationdb
kind: component
level: stub
reviewed: false
category: data/kv
abstract: FoundationDB is a distributed, transactional key-value store designed for large-scale data storage
  across commodity servers.
tags:
- acid-transactions
- horizontal-scalability
- consensus
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://www.foundationdb.org/
  repo: https://github.com/apple/foundationdb
---

## What it is

FoundationDB is a distributed database that organizes data as an ordered key-value store and supports strict ACID transactions across all operations. It uses a layered architecture where the core database provides transactional storage and consensus, while optional higher-level layers provide specialized data models. It is typically used as a foundational storage engine for large-scale, high-throughput applications requiring strong consistency.
