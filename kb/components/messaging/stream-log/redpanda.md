---
id: redpanda
kind: component
level: card
reviewed: true
category: messaging/stream-log
abstract: Kafka-API-compatible streaming platform in a single C++ binary with Raft per partition; since 26.3.1 binary-only under a proprietary licence (internal use, 50-core cap without an enterprise key).
aliases:
- Redpanda Streaming
- Redpanda Community Edition
tags:
- event-driven
- pub-sub
- partitioning
- log-compaction
- consensus
- delivery-semantics
facets:
  delivery_model: [self_hosted, managed]
  license: [LicenseRef-Redpanda-Community-Edition]
  license_class: [proprietary]
  maintenance: active
  delivery: [at_most_once, at_least_once, exactly_once]
  ordering: per_partition
  persistence: [durable]
  replay: supported
  protocols: [kafka, http]
  retention: [time_based, size_based, compacted, tiered_storage]
  coordination: built_in_raft
status:
  latest_version: 26.3.1
  released: 2026-11-20
  as_of: 2026-12-04
links:
  homepage: https://www.redpanda.com/
  docs: https://docs.redpanda.com/streaming/current/
  repo: https://github.com/redpanda-data/redpanda
  community: https://github.com/redpanda-data/community
  changelog: https://docs.redpanda.com/streaming/current/reference/releases/redpanda/
  licence: https://docs.redpanda.com/streaming/current/get-started/licensing/redpanda-community-edition-license/
  licensing_overview: https://docs.redpanda.com/streaming/current/get-started/licensing/overview/
  managed_redpanda_cloud: https://docs.redpanda.com/redpanda-cloud/get-started/cloud-overview/
alternatives:
- kafka
sources:
- {url: https://docs.redpanda.com/streaming/current/get-started/licensing/redpanda-community-edition-license/, retrieved: 2026-12-04}
- {url: https://docs.redpanda.com/streaming/current/get-started/licensing/overview/, retrieved: 2026-12-04}
- {url: https://github.com/redpanda-data/community, retrieved: 2026-12-04}
- {url: https://github.com/redpanda-data/redpanda, retrieved: 2026-12-04}
- {url: https://github.com/redpanda-data/redpanda/blob/dev/licenses/bsl.md, retrieved: 2026-12-04}
- {url: https://docs.redpanda.com/streaming/current/reference/releases/redpanda/, retrieved: 2026-12-04}
- {url: https://www.redpanda.com/blog/redpanda-streaming-26-3, retrieved: 2026-12-04}
- {url: https://docs.redpanda.com/streaming/current/get-started/architecture/, retrieved: 2026-12-04}
- {url: https://docs.redpanda.com/streaming/current/develop/transactions/, retrieved: 2026-12-04}
- {url: https://docs.redpanda.com/streaming/current/develop/kafka-clients/, retrieved: 2026-12-04}
- {url: https://docs.redpanda.com/streaming/current/develop/http-proxy/, retrieved: 2026-12-04}
- {url: https://docs.redpanda.com/streaming/current/reference/properties/cluster-properties/, retrieved: 2026-12-04}
- {url: https://docs.redpanda.com/streaming/current/manage/tiered-storage/, retrieved: 2026-12-04}
- {url: https://docs.redpanda.com/redpanda-cloud/get-started/cloud-overview/, retrieved: 2026-12-04}
---

## What it is

Redpanda is a streaming platform that speaks the **Kafka API**, so existing Kafka clients work with it. It is a single C++ binary (built on the Seastar thread-per-core framework, with no JVM and no ZooKeeper). Every partition is its own Raft group. Redpanda Data, Inc. develops it, and it includes an HTTP proxy (REST) for producing and consuming.

**Licensing changed sharply in November 2026.** From 26.3.1 (2026-11-20) Redpanda is distributed **as binaries only**, under the Redpanda Community Edition License:
- use is limited to internal business purposes;
- the community features are capped at **50 cores per organisation**;
- offering it as a streaming or queuing service is prohibited.

The source repository was archived on 2026-11-12. Releases before 26.3.1 were under BUSL-1.1 (core) plus a community licence for enterprise features.

## Best fit / niches

- Kafka-compatible streaming with a simpler footprint: one binary, Raft built in, no separate controller.
- Teams that want a vendor-supported Kafka alternative and are comfortable with a single commercial vendor and its licence.
- Managed options from the vendor: Redpanda Cloud Serverless, and BYOC (it runs in your cloud account).

## Avoid when

- You need an open-source or source-available streaming platform, or neutral governance: use [[kafka]] (Apache-2.0, ASF).
- You run more than 50 cores, or want to build a hosted streaming service, without buying an enterprise licence.
- You rely on Kafka features Redpanda documents as unsupported or ignored. Examples: the `request_percentage` quota; `min.insync.replicas` and `unclean.leader.election.enable` are accepted but have no effect.

## Strengths

- Kafka protocol compatibility, with idempotence and transactions enabled by default. Exactly-once covers consume-transform-produce within Redpanda ([[delivery-semantics]]).
- Raft per partition: an acknowledgement with `acks=all` means a majority of replicas have written the record.
- Safer defaults than Kafka in one respect: topic auto-creation is off by default.
- An HTTP proxy for REST clients (but no topic or ACL management through it).

## Weaknesses

- **Enterprise key required for key features:** tiered storage, RBAC, audit logging, continuous data balancing and Iceberg topics. When a key expires, the cluster keeps running but refuses upgrades to new feature releases.
- **Single-vendor, closed distribution:** no public source for current releases, and no code contributions.
- **Performance claims are the vendor's own** (e.g. better performance with a smaller footprint). Benchmark with your own workload.

## Operational gotchas

- **Weak replication defaults:** `default_topic_replications=1` and `default_topic_partitions=1`. Set replication to 3 for production.
- **Message size:** `kafka_batch_max_bytes` defaults to 1 MiB.
- **Memory per partition:** each partition reserves memory (`topic_memory_per_partition`), and replicas per CPU shard are capped. Plan partition counts with this in mind.
- **Stuck transactions:** a stuck transaction with a long `transaction.timeout.ms` can block `read_committed` consumers.
- **Licence compliance:** monitor core counts. More than 50 cores without a licence counts as using an enterprise feature.

## Scale & cost model

- **Scaling:** add nodes and partitions; tiered storage (enterprise) offloads older data to S3, GCS or Azure.
- **Cost:** free within the community licence limits. Beyond those you need an enterprise subscription or Redpanda Cloud.

## Alternatives

- [[kafka]]: choose it for an Apache-2.0, foundation-governed log with the broadest ecosystem and managed choices (MSK, Confluent Cloud, Google Cloud, Aiven).
