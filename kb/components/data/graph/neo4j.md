---
id: neo4j
kind: component
level: stub
reviewed: true
category: data/graph
abstract: Graph database that stores nodes and relationships, with ACID transactions and the Cypher query language.
tags:
- acid-transactions
facets:
  delivery_model:
  - self_hosted
  - managed
  license_class:
  - open_source
  - proprietary
  maintenance: active
links:
  homepage: https://neo4j.com
  repo: https://github.com/neo4j/neo4j
sources:
- url: https://raw.githubusercontent.com/neo4j/neo4j/HEAD/README.asciidoc
  retrieved: 2026-12-23
- url: https://raw.githubusercontent.com/neo4j/neo4j/HEAD/community/kernel/src/main/java/org/neo4j/kernel/impl/api/KernelImpl.java
  retrieved: 2026-12-23
- url: https://neo4j.com/docs/cypher-manual/current/introduction/
  retrieved: 2026-12-23
---

## What it is

Neo4j models data as nodes connected by relationships instead of tables, which suits queries that follow many connections. It supports ACID transactions and is queried with Cypher. The Community Edition is licensed under GPL version 3 or later; the Enterprise Edition adds closed-source components and needs a commercial licence. Neo4j Aura is the managed service.
