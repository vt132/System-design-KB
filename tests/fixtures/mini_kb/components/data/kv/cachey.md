---
id: cachey
kind: component
level: stub
reviewed: true
category: data/kv
abstract: An imaginary in-memory key-value store used by the test suite.
aliases: [Cachey DB]
tags: [cache-aside, idempotency key]
facets:
  delivery_model: [self_hosted]
  persistence: [snapshot]
links:
  homepage: https://cachey.example/
sources:
  - {url: "https://cachey.example/docs", retrieved: 2026-11-30}
  - {url: "https://cachey.example/blog", retrieved: 2026-10-01}
alternatives: [storey]
---

## What it is

Cachey keeps values in memory and is used with [[cache-aside]] reads. Its snapshots make restarts faster.
