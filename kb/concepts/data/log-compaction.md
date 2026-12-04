---
id: log-compaction
kind: concept
concept_type: technique
level: stub
reviewed: false
category: data
abstract: Keep only the latest record for each key in a log, so the log stays bounded while still holding the full current state.
aliases:
- compacted topic
- key-based compaction
grounding:
- ref: 'Apache Kafka documentation: Log Compaction'
  url: https://kafka.apache.org/documentation/#compaction
grounded: false
---

## Definition

Older values of a key are removed in the background; a special 'tombstone' record deletes a key. Compacted logs are used to rebuild caches and tables from a stream.
