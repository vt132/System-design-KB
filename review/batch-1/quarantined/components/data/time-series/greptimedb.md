---
id: greptimedb
kind: component
level: stub
reviewed: false
category: data/time-series
abstract: GreptimeDB is an open-source observability database designed to store and query metrics, logs,
  and traces in a unified columnar engine over object storage.
tags:
- horizontal-scalability
- eventual-consistency
facets:
  license:
  - Apache-2.0
  maintenance: active
links:
  homepage: https://greptime.com/product/db
  repo: https://github.com/greptimeteam/greptimedb
---

## What it is

GreptimeDB is an open-source time-series and observability database that consolidates metrics, logs, and traces into a single columnar storage engine built on top of object storage. It provides a unified table model enabling users to ingest telemetry data through standard protocols like OpenTelemetry and Prometheus Remote Write. By sharing common identifiers across signals, it allows engineers to correlate metrics, logs, and traces directly using SQL and PromQL without maintaining separate storage backends.
