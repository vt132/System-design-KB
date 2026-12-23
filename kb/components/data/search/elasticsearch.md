---
id: elasticsearch
kind: component
level: stub
reviewed: true
category: data/search
abstract: Distributed search and analytics engine for full-text search, vector search, logs and metrics.
facets:
  delivery_model:
  - self_hosted
  - managed
  license:
  - AGPL-3.0-only
  - SSPL-1.0
  - Elastic-2.0
  license_class:
  - open_source
  - source_available
  maintenance: active
links:
  homepage: https://www.elastic.co/elasticsearch/
  repo: https://github.com/elastic/elasticsearch
sources:
- url: https://raw.githubusercontent.com/elastic/elasticsearch/HEAD/README.asciidoc
  retrieved: 2026-12-23
- url: https://raw.githubusercontent.com/elastic/elasticsearch/HEAD/LICENSE.txt
  retrieved: 2026-12-23
---

## What it is

Elasticsearch stores documents across a cluster and makes them searchable in near real time. Typical uses are full-text and vector search in applications, log and metric analysis, and security event search. By default the source is offered under a choice of AGPL-3.0, SSPL-1.0 or Elastic License 2.0; code under Elastic License 2.0 only is kept in the x-pack folder. It can be self-hosted or used as a managed service from Elastic.
