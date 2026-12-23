---
id: weaviate
kind: component
level: stub
reviewed: false
category: data/vector
abstract: Vector database that stores objects with their embeddings and combines vector search with keyword search
  and filters.
tags:
- horizontal-scalability
facets:
  delivery_model:
  - self_hosted
  - managed
  license:
  - BSD-3-Clause
  license_class:
  - open_source
  - proprietary
  maintenance: active
links:
  homepage: https://weaviate.io/developers/weaviate/
  repo: https://github.com/weaviate/weaviate
sources:
- url: https://raw.githubusercontent.com/weaviate/weaviate/HEAD/README.md
  retrieved: 2026-12-23
- url: https://raw.githubusercontent.com/weaviate/weaviate/HEAD/LICENSE
  retrieved: 2026-12-23
---

## What it is

Weaviate stores data objects together with vectors and searches them by similarity, by keyword or by both. Vectors can be supplied by the application or created on import by an integrated embedding model. Common uses are semantic search, recommendations and retrieval-augmented generation. Most of the code is BSD-3-Clause; the enterprise features in one folder need a commercial licence key. A managed cloud version is available.
