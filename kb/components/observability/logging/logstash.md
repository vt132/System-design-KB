---
id: logstash
kind: component
level: stub
reviewed: true
category: observability/logging
abstract: Log and event processing stage of the Elastic Stack that collects, reshapes and routes events, usually into
  Elasticsearch.
facets:
  delivery_model:
  - self_hosted
  license_class:
  - open_source
  - source_available
  maintenance: active
links:
  homepage: https://www.elastic.co/logstash
  repo: https://github.com/elastic/logstash
sources:
- url: https://raw.githubusercontent.com/elastic/logstash/HEAD/README.md
  retrieved: 2026-12-23
- url: https://raw.githubusercontent.com/elastic/logstash/HEAD/LICENSE.txt
  retrieved: 2026-12-23
---

## What it is

Logstash is the processing stage of the Elastic Stack. A pipeline reads events from several sources at once, parses or enriches them, and writes them to one or more outputs; [[elasticsearch]] is the usual one. Sources, transformations and outputs are plug-ins, and custom ones can be written. Code outside the x-pack folder is Apache-2.0; x-pack is under an Elastic licence. Elastic publishes separate builds marked oss that contain only the Apache-licensed part.
