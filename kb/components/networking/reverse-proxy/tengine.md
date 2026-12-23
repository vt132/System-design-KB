---
id: tengine
kind: component
level: stub
reviewed: false
category: networking/reverse-proxy
abstract: Web server and reverse proxy based on NGINX, developed by Alibaba's Taobao, with HTTP/3 and dynamic configuration.
facets:
  delivery_model:
  - self_hosted
  license:
  - BSD-2-Clause
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://tengine.taobao.org
  repo: https://github.com/alibaba/tengine
sources:
- url: https://raw.githubusercontent.com/alibaba/tengine/HEAD/README.markdown
  retrieved: 2026-12-23
- url: https://raw.githubusercontent.com/alibaba/tengine/HEAD/LICENSE
  retrieved: 2026-12-23
---

## What it is

Tengine is a fork of NGINX that keeps its features and configuration and adds functions needed by large sites. Additions include HTTP/3, active health checks of upstream servers, support for the Chinese SM cryptography standards, and a Kubernetes ingress controller that changes servers and upstreams without a reload.
