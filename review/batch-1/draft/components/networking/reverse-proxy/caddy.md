---
id: caddy
kind: component
level: stub
reviewed: false
category: networking/reverse-proxy
abstract: Caddy is an extensible web server and reverse proxy written in Go that features automatic HTTPS
  provisioning by default.
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://caddyserver.com/
  repo: https://github.com/caddyserver/caddy
---

## What it is

Caddy is a modern, extensible web server and reverse proxy platform designed with automatic HTTPS capabilities by default, managing TLS certificates via Let's Encrypt or ZeroSSL without manual intervention. It supports HTTP/1.1, HTTP/2, and HTTP/3, and can be configured easily using a Caddyfile or dynamically via its native JSON API. Caddy is typically deployed at the network edge to serve static content, proxy backend applications, and handle secure client connections securely and efficiently.
