---
id: apache-airflow
kind: component
level: stub
reviewed: false
category: compute/workflow-engine
abstract: Apache Airflow is an open-source platform used to programmatically author, schedule, and monitor
  complex data and processing workflows.
tags:
- event-driven
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://airflow.apache.org/
  repo: https://github.com/apache/airflow
---

## What it is

Apache Airflow is a workflow orchestration platform that allows developers to define pipelines as code using Python. It uses a directed acyclic graph (DAG) structure to manage task dependencies, scheduling tasks across workers according to specified execution dates and rules. It is typically used for data engineering pipelines, extract-transform-load (ETL) processes, and batch job scheduling.
