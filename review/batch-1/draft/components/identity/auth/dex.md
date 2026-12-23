---
id: dex
kind: component
level: stub
reviewed: false
category: identity/auth
abstract: Dex is a federated OpenID Connect provider that acts as a portal to authenticate users against
  external identity backends.
facets:
  license:
  - Apache-2.0
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://dexidp.io/
  repo: https://github.com/dexidp/dex
---

## What it is

Dex is an identity service that uses OpenID Connect to drive authentication for client applications. It acts as a shim or portal, deferring authentication to external identity providers such as LDAP directories, SAML providers, or third-party services like GitHub and Google. Dex then issues standard JSON Web Tokens (JWTs) that other systems, such as Kubernetes clusters, can consume to verify user identity and authorize access.
