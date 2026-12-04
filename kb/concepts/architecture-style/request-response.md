---
id: request-response
kind: concept
concept_type: architecture-style
level: stub
reviewed: true
category: architecture-style
abstract: A caller sends a request to a specific service and waits for its response.
aliases:
- request/response
- request-reply
- synchronous call
- RPC
- Remote Procedure Invocation
related:
  contrasts:
  - event-driven
grounding:
- source: enterprise-integration-patterns
  item: Request-Reply
  url: https://www.enterpriseintegrationpatterns.com/patterns/messaging/RequestReply.html
- source: microservices-io
  item: Remote Procedure Invocation
  url: https://microservices.io/patterns/communication-style/rpi.html
- source: system-design-primer
  item: Remote procedure call (RPC)
  url: https://github.com/donnemartin/system-design-primer#remote-procedure-call-rpc
---

## Definition

The caller and callee are coupled in time: both must be up, and latency adds up along a chain of calls. Common forms are HTTP/REST, gRPC and RPC over a message broker. It is simple to reason about and gives the caller an immediate answer, which is why most user-facing reads use it.
