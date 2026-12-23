---
id: logging-operator-kube-logging
kind: component
level: stub
reviewed: false
category: observability/logging
abstract: The Logging Operator automates the deployment and configuration of logging pipelines in Kubernetes
  environments using tools like Fluent Bit and Fluentd.
tags:
- microservices
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://kube-logging.dev/
  repo: https://github.com/kube-logging/logging-operator
---

## What it is

The Logging Operator is a Kubernetes operator that manages log collection, transformation, and routing infrastructure. It deploys log collectors on each node to gather container logs, enriches them with Kubernetes metadata, and forwards them to log forwarders. These forwarders then filter, transform, and route the logs to various destination storage backends or observability platforms.
