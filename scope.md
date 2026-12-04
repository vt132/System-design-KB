# Scope

What belongs in the System Design KB. This file is read by people, by contributors' agents, and **verbatim by the LLM triage worker** (docs/04 §4.4), so keep it short and unambiguous. Changes need maintainer review (CODEOWNERS).

## Definition

> **A component** is a deployable or consumable building block of a software system. An architect places it in a design diagram and chooses it from a set of alternatives.
>
> **A concept** is an idea that explains how or why components are used together: a principle, pattern, technique, architecture style, framework or quality attribute.

Ask: *"Would this be a box (component), or a label on an arrow or a design rationale (concept), in a system-design diagram?"* If it's neither, it's out of scope.

## In scope

| Area | Examples (in) |
|---|---|
| Data stores | PostgreSQL, MySQL, Redis, Valkey, MongoDB, Cassandra, Elasticsearch, ClickHouse, pgvector, Neo4j, MinIO |
| Messaging | RabbitMQ, NATS, Kafka, Redpanda, Amazon SQS |
| Networking & edge | NGINX, Envoy, Kong, Istio, Cloudflare (CDN), CoreDNS |
| Compute & orchestration | Kubernetes, AWS Lambda, Temporal, Apache Airflow |
| Observability | Prometheus, OpenTelemetry Collector, Grafana Loki, Jaeger |
| Identity & security | Keycloak, Auth0, HashiCorp Vault |
| Third-party services | Stripe, SePay, VNPay, Twilio, SendGrid, Mapbox; eKYC and e-invoice providers |
| **Component-shaped libraries** (D18) | Job/task queues (Celery, BullMQ, Sidekiq), workflow engines, ORMs that define the data layer (SQLAlchemy, Prisma, Hibernate), resilience libraries that implement a pattern as a unit (Resilience4j, Polly) |
| Concepts | Event-driven architecture, outbox, saga, CQRS, idempotency, consensus, CAP, consistent hashing, DDD, twelve-factor, availability |

**Regional services are in scope** when they meet a need the global options don't (local payment methods, local regulation). Record where they operate with the `regions` facet.

## Out of scope (v1)

| Kind | Examples (out) | Why |
|---|---|---|
| General utility libraries | lodash, requests, Jackson, date-fns | Not a box in a diagram |
| Languages and general frameworks | Python, Go, React, Spring Boot, Django | Too broad; not a choice made at the component level |
| End-user applications | Notion, Slack (as a chat app), Jira | Products people use, not building blocks |
| Developer tooling | IDEs, linters, CI services, package managers | Not part of the running system |
| Hardware and OS distributions | CPUs, Ubuntu | Below the design level |
| Single vendor features | "S3 Object Lock", "Kafka Streams DSL operator X" | Belong inside their component's entry |
| Tutorials, benchmarks, opinion posts | — | Can be *sources*, never entries |

## Borderline rules

1. **The product, not the vendor.** "Amazon SQS" is an entry; "AWS" is not.
2. **A managed version of an open-source engine is not its own entry** (e.g. Amazon RDS for PostgreSQL). List it under `postgres` (facet `delivery_model: managed`, links). Make it a separate entry only if it changes the design trade-offs (e.g. Aurora, Neon).
3. **Forks get their own entry** when governance or licensing differs (Valkey vs. Redis, OpenSearch vs. Elasticsearch). Link them both ways as `alternatives`.
4. **Extensions** (e.g. PostGIS, pgvector) get an entry when they're chosen as a component in their own right; otherwise mention them in the host's card.
5. **When in doubt, propose it** in an issue. Don't add it silently.

## Inclusion bar

An in-scope entry is added when either:
- it is **actively maintained**, with evidence of real adoption from **multiple independent sources**; or
- it fills a **clear niche or regional need** the KB doesn't otherwise cover.

Marketing material doesn't count as evidence. Vendor-submitted entries follow the same rules (see `CONTRIBUTING.md`).
