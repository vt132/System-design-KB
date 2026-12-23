---
id: logstash
kind: component
level: stub
reviewed: false
category: observability/logging
abstract: Logstash is a server-side data processing pipeline used to ingest, transform, and route logs
  and other event data.
links:
  homepage: https://www.elastic.co/logstash
  repo: https://github.com/elastic/logstash
---

## What it is

Logstash is an open-source, server-side data processing pipeline that ingests data from multiple sources simultaneously, transforms it on the fly, and sends it to a designated destination such as Elasticsearch. It operates using a plug-in architecture with inputs, filters, and outputs to handle diverse data formats and routing requirements. Logstash is typically deployed as part of observability stacks to collect, parse, and centralize logs across distributed systems.
