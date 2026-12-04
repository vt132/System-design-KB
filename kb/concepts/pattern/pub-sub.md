---
id: pub-sub
kind: concept
concept_type: pattern
level: stub
reviewed: true
category: pattern
abstract: Publishers send messages to a topic without knowing the receivers; every subscriber gets its own copy.
aliases:
- publish-subscribe
- publish/subscribe
- pub/sub
- fan-out messaging
- Publish-Subscribe Channel
- Publisher-Subscriber
related:
  often-with:
  - event-driven
  contrasts:
  - competing-consumers
grounding:
- source: azure-cloud-design-patterns
  item: Publisher-Subscriber
  url: https://learn.microsoft.com/en-us/azure/architecture/patterns/publisher-subscriber
- source: enterprise-integration-patterns
  item: Publish-Subscribe Channel
  url: https://www.enterpriseintegrationpatterns.com/patterns/messaging/PublishSubscribeChannel.html
---

## Definition

Publishers and subscribers are decoupled: subscribers can be added without changing the publisher. Whether a subscriber that was offline receives missed messages depends on the product (durable subscriptions or a retained log) - plain pub/sub often drops them.
