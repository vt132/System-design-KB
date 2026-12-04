---
id: kafka
kind: component
level: card
reviewed: true
category: messaging/stream-log
abstract: Apache's distributed, partitioned, replicated event log (Apache-2.0) for high-throughput streaming, retention and replay; ZooKeeper-free since 4.0.
aliases:
- Apache Kafka
- Kafka
tags:
- event-driven
- pub-sub
- partitioning
- log-compaction
- consensus
- delivery-semantics
- change-data-capture
- event-sourcing
facets:
  delivery_model: [self_hosted, managed]
  license: [Apache-2.0]
  license_class: [open_source]
  maintenance: active
  delivery: [at_most_once, at_least_once, exactly_once]
  ordering: per_partition
  persistence: [durable]
  replay: supported
  protocols: [kafka]
  retention: [time_based, size_based, compacted, tiered_storage]
  coordination: built_in_raft
status:
  latest_version: 4.4.0
  released: 2026-10-22
  as_of: 2026-12-04
links:
  homepage: https://kafka.apache.org/
  docs: https://kafka.apache.org/documentation/
  repo: https://github.com/apache/kafka
  changelog: https://kafka.apache.org/community/downloads/
  managed_confluent_cloud: https://www.confluent.io/confluent-cloud/
  managed_aws_msk: https://aws.amazon.com/msk/
  managed_gcp: https://cloud.google.com/managed-service-for-apache-kafka
  managed_aiven: https://aiven.io/kafka
alternatives:
- redpanda
- rabbitmq
- nats
sources:
- {url: https://github.com/apache/kafka, retrieved: 2026-12-04}
- {url: https://kafka.apache.org/community/downloads/, retrieved: 2026-12-04}
- {url: https://kafka.apache.org/blog/2026/10/22/apache-kafka-4.4.0-release-announcement/, retrieved: 2026-12-04}
- {url: https://kafka.apache.org/blog/2025/03/18/apache-kafka-4.0.0-release-announcement/, retrieved: 2026-12-04}
- {url: https://kafka.apache.org/blog/2026/02/17/apache-kafka-4.2.0-release-announcement/, retrieved: 2026-12-04}
- {url: https://kafka.apache.org/blog/2024/11/06/apache-kafka-3.9.0-release-announcement/, retrieved: 2026-12-04}
- {url: https://kafka.apache.org/44/design/design/, retrieved: 2026-12-04}
- {url: https://kafka.apache.org/44/configuration/broker-configs/, retrieved: 2026-12-04}
- {url: https://kafka.apache.org/44/operations/basic-kafka-operations/, retrieved: 2026-12-04}
- {url: https://kafka.apache.org/44/operations/tiered-storage/, retrieved: 2026-12-04}
---

## What it is

Apache Kafka is an Apache Software Foundation project, licensed under Apache-2.0. It stores events in **topics** split into **partitions**. Each partition is an ordered, append-only, replicated log on disk. Consumers pull records and track their own offsets, so many independent consumer groups can read, and **replay**, the same data at their own pace.

Since 4.0 (March 2025), Kafka runs entirely on its built-in Raft controller (KRaft); ZooKeeper mode is gone. The project ships releases several times a year; 4.4.0 came out on 2026-10-22.

## Best fit / niches

- The backbone for [[event-driven]] systems: many producers, many independent consumers, and long retention.
- [[change-data-capture]] pipelines, log aggregation, stream processing (Kafka Streams, Flink), and [[event-sourcing]]-style histories.
- Rebuilding state from compacted topics ([[log-compaction]]), such as caches, materialised views and service bootstrap.
- Work-queue consumption on regular topics through share groups, production-ready since 4.2, with dead-letter queues in 4.4.

## Avoid when

- You need per-message routing, priorities or request/reply. Kafka routes by partition only, with no broker-side routing rules or reply-to semantics.
- Volumes are small and simple task queueing is the need: a broker such as [[rabbitmq]] or [[nats]] is easier to run.
- You need ordering across a whole topic. Order is guaranteed only within a partition.

## Strengths

- Very high throughput with durable, replicated storage and replay.
- **Delivery semantics ([[delivery-semantics]]):**
  - at-least-once by default;
  - an idempotent producer that prevents duplicates when resending;
  - transactions that give exactly-once for read-process-write *within Kafka*.
  Exactly-once into external systems needs their cooperation.
- **Retention options:** by time, by size, compaction, and tiered storage (production-ready since 3.9).
- Vendor-neutral governance, and the largest ecosystem of connectors, clients and managed services.

## Weaknesses

- **Partition planning is hard to undo:** you can't reduce a topic's partitions, and adding partitions changes key-to-partition mapping for new records without moving existing data.
- **Tiered storage has limits:** it doesn't support compacted topics, and Kafka ships no production remote-storage plugin, so you must supply one.
- **Heavy to self-run:** capacity, rebalancing and upgrades need care.

## Operational gotchas

- **Weak durability defaults:** `default.replication.factor=1`, `min.insync.replicas=1` and `num.partitions=1`. For production use replication factor 3 with `min.insync.replicas=2` and `acks=all`.
- **Topics are auto-created by default** (`auto.create.topics.enable=true`): a typo creates a topic. Disable it in production.
- **Default retention** is 7 days with no size cap, so plan disk accordingly.
- **Batch size limit:** `message.max.bytes` defaults to about 1 MiB per batch.
- **Upgrade notes for 4.4:** `broker.id` is deprecated in favour of `node.id`, and storage formatting changed. Read the upgrade notes.

## Scale & cost model

- **Scaling:** scale out by adding brokers and partitions. Partition count caps consumer parallelism per group.
- **Cost:** disk (retention × throughput × replication factor), network between brokers, and operational effort.
- **Managed services (as of 2026-12-04):** Confluent Cloud, Amazon MSK, Google Cloud Managed Service for Apache Kafka and Aiven.

## Alternatives

- [[redpanda]]: choose it for the Kafka API in a single C++ binary with no JVM, and Raft per partition, if its licence works for you. Since 26.3.1 it is binary-only, limited to 50 cores without an enterprise key.
- [[rabbitmq]]: choose it for routing-rich work queues, priorities and RPC, rather than a replayable log.
- [[nats]]: choose it for lightweight subject-based messaging and request/reply, with JetStream when you need persistence.
