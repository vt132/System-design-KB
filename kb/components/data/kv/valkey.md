---
id: valkey
kind: component
level: card
reviewed: true
category: data/kv
abstract: BSD-licensed, Linux Foundation fork of Redis 7.2; a Redis-compatible in-memory data-structure server, offered by the major cloud providers.
aliases:
- Valkey server
tags:
- cache-aside
- pub-sub
- rate-limiting
- replication
- partitioning
- eventual-consistency
facets:
  delivery_model: [self_hosted, managed]
  license: [BSD-3-Clause]
  license_class: [open_source]
  maintenance: active
  data_model: data_structures
  persistence: [none, snapshot, append_only_log]
  clustering: [single_node, primary_replica, sharded_cluster]
  protocol: [resp]
status:
  latest_version: 9.2.1
  released: 2026-11-25
  as_of: 2026-12-04
links:
  homepage: https://valkey.io/
  docs: https://valkey.io/topics/
  repo: https://github.com/valkey-io/valkey
  changelog: https://github.com/valkey-io/valkey/releases
  migration: https://valkey.io/topics/migration/
  governance: https://github.com/valkey-io/valkey/blob/unstable/GOVERNANCE.md
  managed_aws_elasticache: https://aws.amazon.com/elasticache/
  managed_aws_memorydb: https://aws.amazon.com/memorydb/
  managed_gcp_memorystore: https://docs.cloud.google.com/memorystore/docs/valkey
  managed_aiven: https://aiven.io/valkey
alternatives:
- redis
sources:
- {url: https://www.linuxfoundation.org/press/linux-foundation-launches-open-source-valkey-community, retrieved: 2026-12-04}
- {url: https://github.com/valkey-io/valkey/releases/tag/9.2.1, retrieved: 2026-12-04}
- {url: https://valkey.io/download/releases/, retrieved: 2026-12-04}
- {url: https://github.com/valkey-io/valkey/blob/unstable/GOVERNANCE.md, retrieved: 2026-12-04}
- {url: https://valkey.io/topics/migration/, retrieved: 2026-12-04}
- {url: https://valkey.io/topics/replication/, retrieved: 2026-12-04}
- {url: https://valkey.io/topics/cluster-tutorial/, retrieved: 2026-12-04}
- {url: https://valkey.io/topics/persistence/, retrieved: 2026-12-04}
- {url: https://valkey.io/topics/strings/, retrieved: 2026-12-04}
- {url: https://valkey.io/topics/modules-intro/, retrieved: 2026-12-04}
- {url: https://valkey.io/blog/introducing-valkey-9/, retrieved: 2026-12-04}
- {url: https://valkey.io/blog/valkey-9.2-release/, retrieved: 2026-12-04}
- {url: https://raw.githubusercontent.com/valkey-io/valkey/unstable/valkey.conf, retrieved: 2026-12-04}
---

## What it is

Valkey is the Linux Foundation fork of Redis, announced in March 2024 after Redis left the BSD licence. It continues from Redis 7.2.4 under **BSD-3-Clause**. A Technical Steering Committee governs it, with at most one third of its members from any one organisation. Backers at launch included AWS, Google Cloud, Oracle, Ericsson and Snap. It has the same in-memory data-structure model, RESP protocol, replication and cluster design as Redis.

## Best fit / niches

- Everything Redis is used for: caches ([[cache-aside]]), sessions, [[rate-limiting]], leaderboards, TTL keys, lightweight [[pub-sub]].
- Organisations that need an OSI open-source licence and neutral, multi-vendor governance.
- Teams on AWS, Google Cloud or Aiven, where Valkey is offered as a managed engine.
- Moving off Redis 7.2 or earlier: the project says this is "effectively an upgrade".

## Avoid when

- You depend on features added to Redis after the fork (Redis 8's built-in query engine and vector sets). Valkey has its own separate JSON, Bloom and Search modules, and their commands and behaviour may differ.
- You must load data files from Redis 7.4 or later: the migration guide states they're not compatible.
- The data must survive any failover without loss. Replication is asynchronous, as in Redis.

## Strengths

- Permissive BSD licence and a foundation-governed, multi-vendor community.
- Drop-in compatible with Redis OSS ≤ 7.2 clients and RDB files. Modules written against the Redis module API still work.
- Rapid development:
  - 9.0 (Oct 2025) added atomic slot migration, numbered databases in cluster mode and hash-field expiration.
  - 9.2 (Nov 2026) added forkless snapshots and full syncs, LZ4-compressed replication, and B+tree large sorted sets.
- Several maintained release lines, with security fixes back-ported (9.1, 9.0, 8.1, 8.0, 7.2 as of November 2026).

## Weaknesses

- Memory-bound capacity, as in Redis.
- [[eventual-consistency|Eventually consistent]] replication; the cluster doesn't guarantee strong consistency.
- Cluster multi-key operations need all keys in one hash slot (16,384 slots).
- Diverging from Redis: newer features and the data-file format differ between the two, so "Redis-compatible" now means "compatible with Redis 7.2".

## Operational gotchas

- **Default `maxmemory-policy` is `noeviction`:** writes fail when memory is full unless you choose an eviction policy.
- **Persistence:** AOF with `appendfsync everysec` can lose about 1 second of writes. The forkless snapshots in 9.2 avoid fork stalls but cost 4 bytes of memory per key.
- **WAIT / WAITAOF don't make it a CP system:** an acknowledged write can still be lost in a failover.
- **Migrating from Redis 7.4+** needs a logical copy (e.g. replaying data) rather than loading its RDB files.

## Scale & cost model

- **Scaling:** the project claims clusters of up to 2,000 nodes and over 1 billion requests per second (Valkey 9.0 announcement; vendor claim).
- **Cost:** memory size and replica count drive the cost. The software itself is free.
- **Managed services (as of 2026-12-04):** Amazon ElastiCache, Amazon MemoryDB (with a Multi-AZ transaction log for durability), Google Memorystore for Valkey, and Aiven.

## Alternatives

- [[redis]]: choose it when you need Redis 8's built-in query engine, vector sets or JSON, or Redis Ltd.'s enterprise support, and its licences (AGPLv3 / RSALv2 / SSPLv1) are acceptable.
- [[postgres]]: choose it when durability and transactions matter more than sub-millisecond access.
