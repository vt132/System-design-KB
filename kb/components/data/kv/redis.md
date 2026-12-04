---
id: redis
kind: component
level: card
reviewed: true
category: data/kv
abstract: In-memory data-structure server for caching, sessions, rate limits, queues and leaderboards; tri-licensed AGPLv3 / RSALv2 / SSPLv1 since Redis 8.
aliases:
- Redis Open Source
- Redis Community Edition
- Redis OSS
tags:
- cache-aside
- pub-sub
- rate-limiting
- replication
- partitioning
- eventual-consistency
facets:
  delivery_model: [self_hosted, managed]
  license: [AGPL-3.0-only, LicenseRef-RSALv2, SSPL-1.0]
  license_class: [open_source, source_available]
  maintenance: active
  data_model: data_structures
  persistence: [none, snapshot, append_only_log]
  clustering: [single_node, primary_replica, sharded_cluster]
  protocol: [resp]
status:
  latest_version: 8.12.0
  released: 2026-11-22
  as_of: 2026-12-04
links:
  homepage: https://redis.io/
  docs: https://redis.io/docs/latest/
  repo: https://github.com/redis/redis
  changelog: https://github.com/redis/redis/releases
  licenses: https://redis.io/legal/licenses/
  managed_redis_cloud: https://redis.io/cloud/
  managed_azure: https://learn.microsoft.com/en-us/azure/redis/overview
  managed_aws_elasticache: https://aws.amazon.com/elasticache/
alternatives:
- valkey
sources:
- {url: https://redis.io/legal/licenses/, retrieved: 2026-12-04}
- {url: https://github.com/redis/redis/blob/unstable/LICENSE.txt, retrieved: 2026-12-04}
- {url: https://redis.io/blog/agplv3/, retrieved: 2026-12-04}
- {url: https://redis.io/blog/redis-adopts-dual-source-available-licensing/, retrieved: 2026-12-04}
- {url: https://github.com/redis/redis/releases/tag/8.12.0, retrieved: 2026-12-04}
- {url: https://redis.io/docs/latest/develop/get-started/faq/, retrieved: 2026-12-04}
- {url: https://redis.io/docs/latest/develop/data-types/strings/, retrieved: 2026-12-04}
- {url: https://redis.io/docs/latest/operate/oss_and_stack/management/replication/, retrieved: 2026-12-04}
- {url: https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/, retrieved: 2026-12-04}
- {url: https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/, retrieved: 2026-12-04}
- {url: https://redis.io/docs/latest/develop/reference/eviction/, retrieved: 2026-12-04}
- {url: https://raw.githubusercontent.com/redis/redis/unstable/redis.conf, retrieved: 2026-12-04}
- {url: https://docs.cloud.google.com/memorystore/docs/redis, retrieved: 2026-12-04}
---

## What it is

Redis keeps all data in memory and offers server-side data structures (strings, hashes, lists, sets, sorted sets, streams) with atomic operations, spoken over the RESP protocol. Since Redis 8, JSON, a query engine (including vector search), time series and probabilistic structures are built into the core. Redis Ltd. develops it; contributions require a CLA.

**Licensing changed twice.** Up to 7.2 it was BSD-3-Clause. From 7.4 (2024) it was RSALv2 or SSPLv1, which are source-available, not OSI open source. Since 8.0 (May 2025) users may choose **AGPLv3**, RSALv2 or SSPLv1.

## Best fit / niches

- Caches in front of a database ([[cache-aside]]), sessions, feature flags.
- Counters, [[rate-limiting]], leaderboards (sorted sets), short-lived locks and deduplication keys with TTLs.
- Lightweight queues and [[pub-sub]] fan-out where losing a message during a failover is acceptable.
- Teams that want the built-in JSON, search and vector features in one engine.

## Avoid when

- The dataset can't fit in memory. The docs describe the in-memory model as limiting datasets to what fits in memory.
- Acknowledged writes must never be lost. Replication is asynchronous, and the docs state that WAIT doesn't make Redis a CP system.
- You need multi-key transactions across a sharded cluster without designing keys around hash slots.
- Licence policy forbids AGPL and source-available licences: consider [[valkey]] (BSD).

## Strengths

- Sub-millisecond operations on rich data structures with atomic commands and Lua scripting.
- Flexible persistence: none, RDB snapshots, AOF log, or both.
- Built-in replication and Redis Cluster (16,384 hash slots) for scaling out.
- Large ecosystem of RESP clients, and widely offered as a managed service.

## Weaknesses

- Memory is the capacity limit and the main cost driver.
- [[eventual-consistency|Eventually consistent]] replicas, and the cluster doesn't guarantee strong consistency.
- In a cluster, multi-key commands, transactions and scripts only work when all keys hash to the same slot (use hash tags).
- The licence history makes some organisations cautious. Some managed offerings lag behind on versions: Google Memorystore for Redis lists compatibility with open-source Redis 7.2 and earlier.

## Operational gotchas

- **Default `maxmemory-policy` is `noeviction`.** When memory is full, writes fail instead of evicting keys. Set an eviction policy (e.g. `allkeys-lru`) for cache use. LRU and LFU are sampling-based approximations.
- **Persistence trade-offs:** with RDB snapshots you can lose the last minutes of data. AOF with the default `appendfsync everysec` can lose about 1 second. Forking to save can briefly stall large instances.
- **Fork memory:** snapshotting relies on `fork()`. The FAQ recommends `vm.overcommit_memory=1`, otherwise saving can fail when free memory is low.
- **Empty-primary wipe:** a primary with persistence disabled that restarts automatically comes back empty and replicates that empty dataset to its replicas.
- **Value size:** a string value is limited to 512 MB by default. Very large values hurt latency long before that.

## Scale & cost model

- **Scaling:** scale out with Redis Cluster (sharded primaries plus replicas); scale reads with replicas.
- **Cost:** memory size, replica count and persistence I/O drive the cost.
- **Managed services (as of 2026-12-04):** Redis Cloud, Azure Managed Redis and Amazon ElastiCache. Engines and versions vary by provider, so check which one you get.

## Alternatives

- [[valkey]]: choose it when you want a BSD-licensed, foundation-governed engine compatible with Redis 7.2. It's also the engine major clouds now offer. Note that data files from Redis 7.4+ don't load into Valkey.
- [[postgres]]: choose it when the data must be durable and transactional, and a cache in front of it isn't justified yet.
- [[nats]]: choose it for pub/sub or queueing as the main job rather than a side feature.
