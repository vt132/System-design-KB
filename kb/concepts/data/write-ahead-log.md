---
id: write-ahead-log
kind: concept
concept_type: technique
level: stub
reviewed: true
category: data
abstract: Changes are written to a sequential log before the data files, so committed work survives a crash.
aliases:
- WAL
- redo log
- journaling
related:
  often-with:
  - durability
  - replication
  - change-data-capture
grounding:
- source: patterns-of-distributed-systems
  item: Write-Ahead Log
  url: https://martinfowler.com/articles/patterns-of-distributed-systems/write-ahead-log.html
---

## Definition

On restart the database replays the log. The same log often feeds replication and change data capture, which makes it central to durability and integration.
