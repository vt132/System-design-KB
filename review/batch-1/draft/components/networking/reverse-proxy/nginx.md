---
id: nginx
kind: component
level: stub
reviewed: false
category: networking/reverse-proxy
abstract: NGINX is an open-source web server, reverse proxy, load balancer, and content cache used to
  manage web traffic and scale application performance.
tags:
- rate-limiting
- horizontal-scalability
facets:
  license:
  - BSD-2-Clause
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://nginx.org/
  repo: https://github.com/nginx/nginx
---

## What it is

NGINX is a high-performance HTTP server and reverse proxy that handles incoming client requests and distributes them across backend servers. It uses an asynchronous, event-driven architecture to efficiently handle high concurrency with low memory usage. It is typically deployed at the edge of a network to act as a load balancer, terminate SSL/TLS, cache static content, and enforce rate limiting.
