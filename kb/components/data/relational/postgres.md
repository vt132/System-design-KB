---
id: postgres
kind: component
level: card
reviewed: true
category: data/relational
abstract: Community-developed, extensible open-source relational database; the default choice for transactional workloads that need strong SQL, integrity and rich data types.
aliases:
- PostgreSQL
- Postgres
- pg
tags:
- acid-transactions
- mvcc
- write-ahead-log
- replication
- change-data-capture
- outbox
facets:
  delivery_model: [self_hosted, managed]
  license: [PostgreSQL]
  license_class: [open_source]
  maintenance: active
  replication: [async, sync]
  write_scaling: [single_primary]
  max_isolation: serializable
  wire_protocol: postgresql
status:
  latest_version: "19.0"
  released: 2026-11-19
  as_of: 2026-12-04
links:
  homepage: https://www.postgresql.org/
  docs: https://www.postgresql.org/docs/current/
  repo: https://git.postgresql.org/gitweb/?p=postgresql.git
  repo_mirror: https://github.com/postgres/postgres
  changelog: https://www.postgresql.org/docs/release/
  versioning_policy: https://www.postgresql.org/support/versioning/
  managed_aws_rds: https://aws.amazon.com/rds/postgresql/
  managed_gcp_cloud_sql: https://cloud.google.com/sql/postgresql
  managed_azure: https://azure.microsoft.com/en-us/products/postgresql
alternatives:
- mysql
sources:
- {url: https://www.postgresql.org/about/licence/, retrieved: 2026-12-04}
- {url: https://www.postgresql.org/support/versioning/, retrieved: 2026-12-04}
- {url: https://www.postgresql.org/docs/19/release-19.html, retrieved: 2026-12-04}
- {url: https://www.postgresql.org/developer/core/, retrieved: 2026-12-04}
- {url: https://www.postgresql.org/docs/current/limits.html, retrieved: 2026-12-04}
- {url: https://www.postgresql.org/docs/current/routine-vacuuming.html, retrieved: 2026-12-04}
- {url: https://www.postgresql.org/docs/current/connect-estab.html, retrieved: 2026-12-04}
- {url: https://www.postgresql.org/docs/current/hot-standby.html, retrieved: 2026-12-04}
- {url: https://www.postgresql.org/docs/current/warm-standby.html, retrieved: 2026-12-04}
- {url: https://www.postgresql.org/docs/current/different-replication-solutions.html, retrieved: 2026-12-04}
- {url: https://www.postgresql.org/docs/current/transaction-iso.html, retrieved: 2026-12-04}
- {url: https://www.postgresql.org/about/, retrieved: 2026-12-04}
---

## What it is

PostgreSQL is a relational database developed by the PostgreSQL Global Development Group, a community project with no single owning company, under the permissive PostgreSQL License. It provides full ACID transactions with [[mvcc]], a [[write-ahead-log]], rich SQL (the project claims 170 of the 177 mandatory SQL:2023 Core features) and deep extensibility: custom types, functions, index methods and procedural languages without recompiling. A new major version ships about once a year, and each is supported for 5 years. As of 2026-12-04, versions 15–19 are supported.

## Best fit / niches

- The system of record for transactional (OLTP) applications that need [[acid-transactions]], constraints and joins.
- Mixed workloads: relational tables, JSON documents and full-text search in one engine, plus a large extension ecosystem.
- Event-driven systems that need a reliable [[outbox]], or [[change-data-capture]] through logical decoding.

## Avoid when

- Writes must scale beyond one primary, and you don't want an extension or an application-level sharding layer. Core PostgreSQL has a single read/write primary and no native sharding.
- You need synchronous multi-primary writes: the docs state PostgreSQL doesn't offer this.
- The workload is mainly large analytical scans over huge datasets: a columnar OLAP engine fits better.

## Strengths

- **Correctness:** true `SERIALIZABLE` isolation (Serializable Snapshot Isolation); the default is `READ COMMITTED`.
- **Extensibility and SQL features:** rarely the limiting factor.
- **Mature replication:** streaming replication (asynchronous by default, optionally synchronous, with priority or quorum standbys) plus logical replication.
- **Governance:** a permissive licence and community governance, so there's no relicensing risk from a single vendor.

## Weaknesses

- **Write scaling stops at one primary** in core, and no single query can use more than one server without an add-on such as PL/Proxy.
- **Process per connection:** each client connection is a server process, so large connection counts need a pooler.
- **MVCC bloat:** updates and deletes leave dead row versions that vacuum must clean up.
- **Major upgrades are deliberate projects:** they need `pg_upgrade`, dump/restore or logical replication, and version 19 includes compatibility breaks (e.g. `standard_conforming_strings` always on; RADIUS authentication removed).

## Operational gotchas

- **Transaction ID wraparound:** transaction ids are 32-bit, so every table must be vacuumed at least once every 2 billion transactions. Close to the limit, the server refuses new write transactions. Monitor autovacuum and transaction id age.
- **Hot-standby conflicts:** long queries on replicas get cancelled after `max_standby_streaming_delay`. Enabling `hot_standby_feedback` avoids this, but can bloat tables on the primary.
- **Replica lag:** asynchronous replicas serve stale reads. PostgreSQL 19 adds a `WAIT` command for read-your-writes on standbys, and `REPACK CONCURRENTLY` to reclaim space online.

## Scale & cost model

- **Documented limits:** unlimited database size; a table up to 32 TB with the default 8 KB block; a field up to 1 GB; at most 1,600 columns per table.
- **Scaling:** scale up vertically, add read replicas, use connection pooling, then partition or shard with extensions or in the application.
- **Cost:** the software is free; costs are infrastructure or a managed service (e.g. Amazon RDS, Google Cloud SQL, Azure Database for PostgreSQL).

## Alternatives

- [[mysql]]: choose it when your team, tooling or hosting is MySQL-centric, or you want built-in multi-primary Group Replication and accept its limitations.
- [[redis]] / [[valkey]]: add one *in front of* Postgres for sub-millisecond caching, counters or rate limits. They don't replace it as the system of record.
