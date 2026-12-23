---
id: dagu
kind: component
level: stub
reviewed: false
category: compute/workflow-engine
abstract: Dagu is a local-first workflow engine for scheduling and orchestrating tasks using declarative
  YAML configuration.
tags:
- event-driven
facets:
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://dagu.sh
  repo: https://github.com/dagucloud/dagu
---

## What it is

Dagu is a self-contained workflow engine packaged as a single binary that requires no external database or message broker. It allows users to define directed acyclic graphs (DAGs) using declarative YAML files to run existing scripts, containers, and commands. It is typically used for local-first operations, internal automation, and managing dependencies, schedules, and retries.
