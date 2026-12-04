---
id: rabbitmq
kind: component
level: card
reviewed: true
category: messaging/broker
abstract: Mature open-source message broker (MPL-2.0) with flexible exchange-based routing, quorum queues and replayable streams; speaks AMQP 0-9-1, AMQP 1.0, MQTT and STOMP.
aliases:
- RabbitMQ server
- Rabbit
tags:
- competing-consumers
- pub-sub
- dead-letter-queue
- request-response
- delivery-semantics
- consensus
facets:
  delivery_model: [self_hosted, managed]
  license: [MPL-2.0]
  license_class: [open_source]
  maintenance: active
  delivery: [at_most_once, at_least_once]
  ordering: per_queue
  persistence: [durable]
  replay: supported
  protocols: [amqp_0_9_1, amqp_1_0, mqtt, stomp]
  routing: [point_to_point, topic_wildcards, fanout, header_based, request_reply]
status:
  latest_version: 4.4.1
  released: 2026-11-16
  as_of: 2026-12-04
links:
  homepage: https://www.rabbitmq.com/
  docs: https://www.rabbitmq.com/docs
  repo: https://github.com/rabbitmq/rabbitmq-server
  changelog: https://github.com/rabbitmq/rabbitmq-server/releases
  release_information: https://www.rabbitmq.com/release-information
  managed_amazon_mq: https://aws.amazon.com/amazon-mq/
  managed_cloudamqp: https://www.cloudamqp.com/
alternatives:
- nats
- kafka
sources:
- {url: https://github.com/rabbitmq/rabbitmq-server/blob/main/LICENSE, retrieved: 2026-12-04}
- {url: https://www.rabbitmq.com/blog/2024/05/31/new-community-support-policy, retrieved: 2026-12-04}
- {url: https://www.rabbitmq.com/release-information, retrieved: 2026-12-04}
- {url: https://github.com/rabbitmq/rabbitmq-server/releases/tag/v4.4.0, retrieved: 2026-12-04}
- {url: https://www.rabbitmq.com/docs/reliability, retrieved: 2026-12-04}
- {url: https://www.rabbitmq.com/docs/queues, retrieved: 2026-12-04}
- {url: https://www.rabbitmq.com/docs/quorum-queues, retrieved: 2026-12-04}
- {url: https://www.rabbitmq.com/docs/streams, retrieved: 2026-12-04}
- {url: https://www.rabbitmq.com/docs/protocols, retrieved: 2026-12-04}
- {url: https://www.rabbitmq.com/docs/exchanges, retrieved: 2026-12-04}
- {url: https://www.rabbitmq.com/docs/direct-reply-to, retrieved: 2026-12-04}
- {url: https://www.rabbitmq.com/docs/configure, retrieved: 2026-12-04}
- {url: https://www.rabbitmq.com/docs/metadata-store, retrieved: 2026-12-04}
---

## What it is

RabbitMQ is a message broker developed by Broadcom's RabbitMQ team under MPL-2.0. Tanzu RabbitMQ is the commercial edition. Publishers send messages to **exchanges** (direct, topic, fanout, headers and more), and those route copies to **queues**. It offers three queue types:
- **Quorum queues:** Raft-replicated and always durable.
- **Classic queues:** not replicated. Classic mirroring was removed in 4.0.
- **Streams:** replicated, append-only logs that consumers can replay from an offset or timestamp.

Since 4.3, Khepri is the only metadata store.

## Best fit / niches

- Work queues with [[competing-consumers]], retries and [[dead-letter-queue|dead-lettering]].
- Routing-heavy integration: wildcard topics, fanout, header-based routing and many independent queues.
- Mixed protocol estates: AMQP 0-9-1, AMQP 1.0 (core since 4.0), MQTT 3.1–5.0 and STOMP through plugins.
- Lightweight RPC with Direct Reply-To ([[request-response]] over the broker; at-most-once).

## Avoid when

- You need long-term event retention with many independent re-readers at high throughput as the main pattern: a stream log such as [[kafka]] is purpose-built for that (RabbitMQ streams cover moderate cases).
- You expect "exactly once": RabbitMQ offers at-most-once or at-least-once. Publisher retransmits can duplicate messages, so consumers must be [[idempotency|idempotent]].
- Everything goes through one giant queue. Each queue replica runs on a single CPU core, and the docs call a single queue an anti-pattern.

## Strengths

- The most flexible routing model among common brokers.
- Reliable delivery with publisher confirms, consumer acknowledgements and Raft-based quorum queues.
- Per-queue FIFO ordering, with priorities, TTLs and delayed delivery (on quorum queues since 4.4).
- Mature tooling and a management UI. Managed by Amazon MQ and CloudAMQP.

## Weaknesses

- Throughput is per queue: scaling means more queues, or partitioned super streams.
- Quorum queues have higher latency and need memory for the write-ahead log (default 512 MiB; plan for 3–4× that). They aren't meant for transient queues or backlogs of millions of messages.
- **Free patches stop sooner:** since May 2024, community patches go only to current release series; older series are patched only for paying Tanzu customers. Community support for 4.3 ends 2027-01-31, and for 4.4 on 2027-07-31.

## Operational gotchas

- **Delivery limit:** quorum queues drop or dead-letter a message after 20 delivery attempts by default (since 4.0). Configure a dead-letter target.
- **Unbounded streams:** they grow until the disk is full unless you set retention.
- **Flow control:** the memory high watermark (default 0.6 of RAM) and `disk_free_limit` (default 50 MB) block publishers when reached.
- **Message size:** `max_message_size` defaults to 16 MiB. Keep payloads small.
- **Upgrade notes:** 4.3 blocks transient non-exclusive classic queues by default, and 4.4.0 has breaking API and header changes. Read the release notes before upgrading.

## Scale & cost model

- **Scaling:** scale out by spreading queues across cluster nodes, and use super streams for partitioned streaming.
- **Cost:** the software is free (MPL-2.0); costs are infrastructure, managed services (Amazon MQ, CloudAMQP), or a Tanzu subscription for extended patches and commercial features.

## Alternatives

- [[nats]]: choose it for very lightweight, low-latency messaging with subject wildcards and request/reply, plus JetStream when you need persistence.
- [[kafka]]: choose it when events must be retained and replayed by many consumers at high throughput, with ordering per partition.
