---
id: consensus
kind: concept
concept_type: technique
level: stub
reviewed: true
category: distributed
abstract: A protocol that lets a group of nodes agree on a value or an ordered log, even if some nodes fail.
aliases:
- consensus algorithm
- Raft
- Paxos
related:
  often-with:
  - replication
grounding:
- source: patterns-of-distributed-systems
  item: Paxos
  url: https://martinfowler.com/articles/patterns-of-distributed-systems/paxos.html
- source: patterns-of-distributed-systems
  item: Majority Quorum
  url: https://martinfowler.com/articles/patterns-of-distributed-systems/quorum.html
- ref: The Raft Consensus Algorithm
  url: https://raft.github.io/
---

## Definition

Raft and Paxos-family protocols need a majority (quorum) of nodes to make progress, so a cluster of 2f+1 nodes tolerates f failures. Many databases and brokers use consensus for leader election, metadata and replicated logs.
