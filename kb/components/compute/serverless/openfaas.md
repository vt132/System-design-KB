---
id: openfaas
kind: component
level: stub
reviewed: true
category: compute/serverless
abstract: Framework for running functions and small services on Kubernetes from container images; the free edition
  restricts commercial use.
tags:
- event-driven
facets:
  delivery_model:
  - self_hosted
  license_class:
  - source_available
  maintenance: active
links:
  homepage: https://www.openfaas.com
  repo: https://github.com/openfaas/faas
sources:
- url: https://raw.githubusercontent.com/openfaas/faas/HEAD/README.md
  retrieved: 2026-12-23
- url: https://raw.githubusercontent.com/openfaas/faas/HEAD/EULA.md
  retrieved: 2026-12-23
- url: https://www.openfaas.com/pricing/
  retrieved: 2026-12-23
---

## What it is

OpenFaaS packages code or an existing binary as an OCI image and runs it as a function on Kubernetes, scaling with demand. Functions can be triggered over HTTP or on a schedule; triggers from event sources such as [[kafka]] are part of the paid editions. The Community Edition is not open source: its licence allows commercial use only as a trial of up to 60 days on one installation. Business use needs one of the paid editions.
