---
id: blocky
kind: component
level: stub
reviewed: false
category: networking/dns
abstract: Blocky is a fast and lightweight DNS proxy and ad-blocker for local networks written in Go,
  supporting modern protocols like DoH, DoT, and DoQ.
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://0xerr0r.github.io/blocky/latest/
  repo: https://github.com/0xerr0r/blocky
---

## What it is

Blocky is a DNS proxy and ad-blocker designed for local networks. It intercepts DNS queries, applies blocklists and allowlists per client group, caches responses, and supports conditional forwarding. It implements modern protocols including DNS over HTTPS, TLS, and QUIC, and integrates with Prometheus for metrics and databases for query logging.
