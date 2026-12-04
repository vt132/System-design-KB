---
id: nats
kind: component
level: card
reviewed: true
category: messaging/broker
abstract: Lightweight, high-performance CNCF-graduated messaging system (Apache-2.0) with subject-based pub/sub, queue groups and request/reply, plus JetStream for persistent, replayable streams.
aliases:
- NATS.io
- nats-server
- JetStream
- NATS JetStream
tags:
- pub-sub
- competing-consumers
- request-response
- delivery-semantics
- consensus
- idempotency
facets:
  delivery_model: [self_hosted, managed]
  license: [Apache-2.0]
  license_class: [open_source]
  maintenance: active
  delivery: [at_most_once, at_least_once, exactly_once]
  ordering: per_stream
  persistence: [in_memory, durable]
  replay: supported
  protocols: [nats, mqtt]
  routing: [point_to_point, topic_wildcards, fanout, request_reply]
status:
  latest_version: 2.15.3
  released: 2026-11-11
  as_of: 2026-12-04
links:
  homepage: https://nats.io/
  docs: https://docs.nats.io/
  repo: https://github.com/nats-io/nats-server
  changelog: https://github.com/nats-io/nats-server/releases
  cncf_project: https://www.cncf.io/projects/nats/
  managed_synadia_cloud: https://docs.synadia.com/cloud
alternatives:
- rabbitmq
- kafka
sources:
- {url: https://github.com/nats-io/nats-server/blob/main/LICENSE, retrieved: 2026-12-04}
- {url: https://www.cncf.io/announcements/2025/05/01/cncf-and-synadia-align-on-securing-the-future-of-the-nats-io-project/, retrieved: 2026-12-04}
- {url: https://www.cncf.io/announcements/2026/11/10/cncf-announces-nats-graduation-solidifying-a-production-ready-foundation-for-messaging-across-cloud-and-edge/, retrieved: 2026-12-04}
- {url: https://github.com/nats-io/nats-server/releases, retrieved: 2026-12-04}
- {url: https://docs.nats.io/nats-concepts/core-nats, retrieved: 2026-12-04}
- {url: https://docs.nats.io/nats-concepts/jetstream, retrieved: 2026-12-04}
- {url: https://docs.nats.io/running-a-nats-service/configuration/clustering/jetstream_clustering, retrieved: 2026-12-04}
- {url: https://github.com/nats-io/nats.docs/blob/master/using-nats/jetstream/model_deep_dive.md, retrieved: 2026-12-04}
- {url: https://github.com/nats-io/nats.docs/blob/master/nats-concepts/jetstream/streams.md, retrieved: 2026-12-04}
- {url: https://github.com/nats-io/nats.docs/blob/master/running-a-nats-service/configuration/README.md, retrieved: 2026-12-04}
- {url: https://github.com/nats-io/nats.docs/blob/master/running-a-nats-service/configuration/mqtt/README.md, retrieved: 2026-12-04}
- {url: https://docs.synadia.com/cloud/user-guides/sc-overview, retrieved: 2026-12-04}
---

## What it is

NATS is a messaging system built around **subjects** (hierarchical names with `*` and `>` wildcards). It comes in two layers:
- **Core NATS:** fire-and-forget [[pub-sub]], queue groups ([[competing-consumers]]) and built-in [[request-response]]. Delivery is at-most-once, with no storage.
- **JetStream** (built into the same server): persistent streams with acknowledgements, replay from any sequence or time, and Raft-replicated storage.

It is licensed under Apache-2.0 and became a CNCF **graduated** project in November 2026. Synadia is the main commercial backer. A 2025 dispute over moving to a source-available licence ended with the server staying Apache-2.0 and the trademarks going to the Linux Foundation.

## Best fit / niches

- Low-latency service-to-service messaging and request/reply between microservices.
- Edge and IoT, and multi-cloud topologies (a small server footprint, and MQTT 3.1.1 support through JetStream).
- One system covering pub/sub, work queues and persistent streams. JetStream also offers key-value and object stores.

## Avoid when

- Clients must speak AMQP, STOMP or the Kafka protocol: NATS supports only its own protocol and MQTT 3.1.1.
- You rely on routing by message headers: routing is by subject.
- Offline subscribers must receive messages, but you plan to use only core NATS. That needs JetStream.

## Strengths

- **Delivery guarantees, from cheap to strong:**
  - core at-most-once;
  - JetStream at-least-once;
  - JetStream "exactly once" through publish deduplication (`Nats-Msg-Id`, default window 2 minutes) plus double acknowledgements.
- Ordering per stream (sequence numbers), and consumers can replay from any point.
- Raft-based JetStream clustering, with up to 5 replicas per stream.
- A neutral licence and foundation governance.

## Weaknesses

- **Exactly-once has limits:** it holds only within the deduplication window and with client cooperation. It is not end-to-end.
- **MQTT support is limited:** messages from NATS to MQTT clients are always delivered at QoS 0, and retained messages are best-effort in clusters.
- **Few managed providers:** managed offerings are mainly from Synadia (Synadia Cloud, or its platform in your own cloud account).

## Operational gotchas

- **Replication defaults to R1:** streams have no failover by default. Use R3 in production, and spread replicas across availability zones. An R1 consumer on an R3 stream is still a single point of failure.
- **Storage location:** `store_dir` defaults to a temporary directory (`/tmp/nats/jetstream`). Set it explicitly.
- **Payload size:** `max_payload` defaults to 1 MB and can be raised to 64 MB, but more than 8 MB isn't recommended. Use the object store for large data.
- **Retention:** limits retention with discard-old is the default, so plan limits per stream.

## Scale & cost model

- **Scaling:** scale out with clusters and super-clusters (gateways). JetStream capacity is planned per stream (replicas, storage type, limits).
- **Cost:** the software is free. Managed options are Synadia Cloud (SaaS) and the Synadia Platform (bring your own cloud, or self-hosted with support).

## Alternatives

- [[rabbitmq]]: choose it for richer routing (exchanges, headers), broad protocol support (AMQP, MQTT 5, STOMP) and mature work-queue features such as dead-lettering and delivery limits.
- [[kafka]]: choose it for a high-throughput, long-retention event log with a large connector ecosystem.
