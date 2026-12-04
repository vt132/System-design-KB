---
id: mysql
kind: component
level: card
reviewed: true
category: data/relational
abstract: Oracle's widely deployed open-source relational database (GPLv2 or commercial), with InnoDB transactions, built-in replication and Group Replication.
aliases:
- MySQL Community Edition
- MySQL Server
tags:
- acid-transactions
- mvcc
- replication
- consensus
- change-data-capture
- outbox
facets:
  delivery_model: [self_hosted, managed]
  license: [GPL-2.0-only]
  license_class: [open_source]
  maintenance: active
  replication: [async, semi_sync, group_consensus]
  write_scaling: [single_primary, multi_primary]
  max_isolation: serializable
  wire_protocol: mysql
status:
  latest_version: 26.10.0.1
  latest_lts: 9.7.4.1
  released: 2026-11-24
  as_of: 2026-12-04
links:
  homepage: https://www.mysql.com/
  docs: https://dev.mysql.com/doc/
  repo: https://github.com/mysql/mysql-server
  changelog: https://dev.mysql.com/doc/relnotes/mysql/9.7/en/
  release_model: https://dev.mysql.com/doc/refman/26.10/en/mysql-releases.html
  governance: https://dev.mysql.com/community/governance-model/
  managed_aws_rds: https://aws.amazon.com/rds/mysql/
  managed_gcp_cloud_sql: https://cloud.google.com/sql/mysql
  managed_azure: https://azure.microsoft.com/en-us/products/mysql
alternatives:
- postgres
sources:
- {url: https://github.com/mysql/mysql-server/blob/trunk/LICENSE, retrieved: 2026-12-04}
- {url: https://www.mysql.com/about/legal/licensing/oem/, retrieved: 2026-12-04}
- {url: https://dev.mysql.com/downloads/mysql/, retrieved: 2026-12-04}
- {url: https://dev.mysql.com/doc/refman/26.10/en/mysql-releases.html, retrieved: 2026-12-04}
- {url: https://dev.mysql.com/doc/relnotes/mysql/8.0/en/, retrieved: 2026-12-04}
- {url: https://dev.mysql.com/community/governance-model/, retrieved: 2026-12-04}
- {url: https://dev.mysql.com/doc/refman/9.7/en/replication.html, retrieved: 2026-12-04}
- {url: https://dev.mysql.com/doc/refman/9.7/en/replication-semisync.html, retrieved: 2026-12-04}
- {url: https://dev.mysql.com/doc/refman/9.7/en/group-replication-background.html, retrieved: 2026-12-04}
- {url: https://dev.mysql.com/doc/refman/9.7/en/group-replication-limitations.html, retrieved: 2026-12-04}
- {url: https://dev.mysql.com/doc/refman/9.7/en/group-replication-system-variables.html, retrieved: 2026-12-04}
- {url: https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-isolation-levels.html, retrieved: 2026-12-04}
- {url: https://dev.mysql.com/doc/refman/9.7/en/innodb-limits.html, retrieved: 2026-12-04}
- {url: https://dev.mysql.com/doc/refman/9.7/en/connection-interfaces.html, retrieved: 2026-12-04}
---

## What it is

MySQL is a relational database owned and mainly developed by Oracle. It is available under GPLv2 (Community Edition) or a commercial licence, and some features (e.g. the thread pool) are Enterprise-only. The default InnoDB engine provides [[acid-transactions]] with [[mvcc]]; the default isolation level is `REPEATABLE READ`. Oracle publishes two release tracks:
- **LTS series:** 5 years of premier support plus 3 years of extended support. The current LTS is 9.7.
- **Innovation releases:** supported only until the next Innovation release. Since 26.x these use calendar versions.

MySQL 8.0 reached end of life in April 2026.

## Best fit / niches

- Transactional web and SaaS backends, especially where the team, tools and hosting are already MySQL-based.
- Read-heavy applications scaled with asynchronous replicas.
- Highly available clusters with automatic failover through Group Replication (a Paxos-based group, up to 9 members).
- Feeding [[change-data-capture]] pipelines from the binary log.

## Avoid when

- You need true multi-primary writes with full SQL semantics: Group Replication's multi-primary mode doesn't support `SERIALIZABLE` or cascading foreign keys, and concurrent DDL across members is unsafe.
- You need to scale writes across many shards: MySQL Server has no native sharding.
- Very large transactions are routine: Group Replication caps transaction size by default (`group_replication_transaction_size_limit` = 150,000,000 bytes).

## Strengths

- Very widely deployed and supported by every major cloud, with a huge operational knowledge base.
- **Replication:** several built-in options:
  - asynchronous (the default);
  - semi-synchronous;
  - Group Replication with consensus-based ordering and split-brain protection (no progress without a majority).
- A predictable LTS release model for conservative upgrade cycles.

## Weaknesses

- **Thread per connection:** the docs note this scales poorly to very many connections, and the thread pool plugin is Enterprise-only.
- **Single owner:** Oracle develops it mostly internally. A community governance model published in June 2026 keeps Oracle as project lead with a majority on the steering committee.
- **InnoDB limits:** 1,017 columns per table, 64 secondary indexes, and a row size of about 8 KB with 16 KB pages (excluding off-page columns).

## Operational gotchas

- **Semi-sync isn't a hard guarantee:** on timeout the source silently falls back to asynchronous replication, so zero data loss on failover requires monitoring that state.
- **Group Replication:** large transactions can get members expelled, and `SELECT … FOR UPDATE` can deadlock in multi-primary mode. Single-primary mode is the default.
- **Innovation releases** may change behaviour or remove features. Pick an LTS series for production.
- **Version format:** version strings now have four parts (e.g. 9.7.4.1), but `VERSION()` still returns three. Check any tooling that parses versions.

## Scale & cost model

- **Scaling:** scale up vertically, add read replicas, use Group Replication for HA, then shard in the application or with an external layer.
- **Documented limits:** InnoDB tables up to 64 TB with 16 KB pages, often capped lower by the file system.
- **Cost:** the software is free under GPLv2. A commercial licence, or MySQL Enterprise or HeatWave, is paid. Managed services include Amazon RDS, Google Cloud SQL and Azure Database for MySQL.

## Alternatives

- [[postgres]]: choose it for stricter SQL, true serializable transactions, rich types and extensions, and community governance under a permissive licence.
- [[redis]] / [[valkey]]: add one in front of MySQL for caching and counters. They don't replace it as the system of record.
