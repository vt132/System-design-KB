---
id: kiali
kind: component
level: stub
reviewed: false
category: networking/service-mesh
abstract: Management and observability console for the Istio service mesh.
facets:
  delivery_model:
  - self_hosted
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://www.kiali.io/
  repo: https://github.com/kiali/kiali
sources:
- url: https://raw.githubusercontent.com/kiali/kiali/HEAD/README.adoc
  retrieved: 2026-12-23
- url: https://kiali.io/docs/features/
  retrieved: 2026-12-23
- url: https://raw.githubusercontent.com/kiali/kiali/HEAD/LICENSE
  retrieved: 2026-12-23
---

## What it is

Kiali is an add-on console for Istio, not a mesh itself. It shows the topology of services in the mesh and their health, displays traces, and validates Istio configuration. It can be installed next to Istio for evaluation or run as a component of a production environment.
