---
id: cratedb
kind: component
level: stub
reviewed: true
category: data/olap
abstract: SQL database that spreads data and queries across a cluster, used for analytics over time-series, document
  and text data.
aliases:
- Crate.io
tags:
- horizontal-scalability
- partitioning
- replication
facets:
  delivery_model:
  - self_hosted
  - managed
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://cratedb.com/database
  repo: https://github.com/crate/crate
sources:
- url: https://raw.githubusercontent.com/crate/crate/HEAD/README.rst
  retrieved: 2026-12-23
- url: https://raw.githubusercontent.com/crate/crate/HEAD/NOTICE
  retrieved: 2026-12-23
- url: https://cratedb.com/docs/crate/reference/en/latest/general/ddl/partitioned-tables.html
  retrieved: 2026-12-23
---

## What it is

CrateDB runs SQL queries in parallel across a shared-nothing cluster. Clients connect over the PostgreSQL wire protocol or an HTTP API. Tables can have dynamic schemas and nested objects, and the engine also handles time-series, geospatial and full-text queries. Tables are sharded and replicated automatically, and can also be partitioned by columns chosen when the table is created. The vendor offers a managed version, CrateDB Cloud.
