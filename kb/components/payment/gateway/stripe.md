---
id: stripe
kind: component
level: card
reviewed: true
category: payment/gateway
abstract: Global payments platform with a developer-first API (cards, wallets, bank debits and transfers, BNPL) plus billing, marketplaces and fraud tools; not available to Vietnam-registered businesses.
aliases:
- Stripe Payments
- Stripe API
tags:
- idempotency
- webhooks
- pci-dss
- rate-limiting
- reconciliation
facets:
  delivery_model: [saas]
  license: [proprietary]
  license_class: [proprietary]
  maintenance: active
  regions: [global]
  payment_methods: [cards, bank_transfer, qr_bank_transfer, ewallet, mobile_wallet, bnpl, direct_debit]
  integration: [hosted_checkout, embedded_ui, payment_links, rest_api, webhooks, sdk]
  pricing_model: [percent_per_transaction, fixed_per_transaction, subscription]
  features: [subscriptions, payouts, marketplace, invoicing, refunds, fraud_detection]
status:
  latest_version: 2026-11-18.endive
  as_of: 2026-12-04
links:
  homepage: https://stripe.com/
  docs: https://docs.stripe.com/api
  changelog: https://docs.stripe.com/changelog
  versioning: https://docs.stripe.com/api/versioning
  pricing: https://stripe.com/pricing
  availability: https://stripe.com/global
  status: https://status.stripe.com/
  sdks: https://docs.stripe.com/sdks
sources:
- {url: https://stripe.com/global, retrieved: 2026-12-04}
- {url: https://stripe.com/pricing, retrieved: 2026-12-04}
- {url: https://docs.stripe.com/payments/payment-methods/overview, retrieved: 2026-12-04}
- {url: https://docs.stripe.com/api/idempotent_requests, retrieved: 2026-12-04}
- {url: https://docs.stripe.com/webhooks, retrieved: 2026-12-04}
- {url: https://docs.stripe.com/api/versioning, retrieved: 2026-12-04}
- {url: https://docs.stripe.com/sandboxes, retrieved: 2026-12-04}
- {url: https://docs.stripe.com/rate-limits, retrieved: 2026-12-04}
- {url: https://docs.stripe.com/security/guide, retrieved: 2026-12-04}
alternatives:
- sepay
---

## What it is

Stripe is a hosted payments platform used through a REST API, SDKs and pre-built UIs: Checkout (a hosted page), Elements / Payment Element (embedded components) and Payment Links. Beyond accepting payments, it provides Billing (subscriptions), Connect (marketplaces and payouts), Invoicing and Radar (fraud screening). Funds settle into a Stripe balance and are then paid out to the merchant's bank account.

**Availability (as of 2026-12-04):** businesses in about 44 standard countries, plus a few extended and preview countries. **Vietnam isn't listed**, so Vietnam-registered entities can't sign up.

## Best fit / niches

- Online businesses in supported countries that want one API for cards, wallets (Apple Pay, Google Pay and others), bank debits and transfers, and BNPL.
- SaaS subscriptions and usage billing; marketplaces that split payments and pay out to sellers.
- Teams that want to minimise PCI scope: with Checkout or Elements, card data never touches your servers.

## Avoid when

- Your legal entity is in an unsupported country (e.g. Vietnam), or you mainly need local methods Stripe doesn't support. VietQR / NAPAS and Vietnamese e-wallets aren't in its payment-methods overview.
- You need money to settle directly into your own bank account with no intermediary balance.
- You want to self-host or avoid vendor lock-in: it is SaaS only.

## Strengths

- **Idempotent requests:** every v1 `POST` accepts an `Idempotency-Key` header (up to 255 characters). Stripe stores the first response, including errors, and rejects reuse with different parameters. Keys may be pruned after at least 24 hours.
- **Signed webhooks:** `Stripe-Signature` (HMAC-SHA256 over timestamp and body) with secret rotation; retries for up to 3 days in live mode.
- **Predictable API versioning:** date-based versions; monthly releases without breaking changes, and two major releases per year that may break.
- Isolated sandboxes for testing, and official SDKs in many languages.

## Weaknesses

- Fees are a percentage plus a fixed fee per card payment (e.g. 2.9% + 30¢ for domestic US cards as of 2026-12-04; prices vary by country). Add-ons such as Billing and Radar cost extra.
- **Lock-in:** customer, subscription and payment-method data live in Stripe.
- **No ordering guarantee:** webhook events may arrive out of order or more than once.

## Operational gotchas

- **Deduplicate webhooks** by event id, return 2xx quickly and process asynchronously ([[webhooks]], [[idempotency]]).
- **Rate limits:** about 100 requests/s in live mode and 25/s in a sandbox globally, with 25/s per endpoint by default. Concurrent writes to one object can fail with `lock_timeout` (HTTP 429). Don't load-test against a sandbox.
- **Pin the API version** and upgrade deliberately. The major releases twice a year can remove parameters.
- **Reconcile** payouts and balances with your ledger on a schedule ([[reconciliation]]). Don't rely only on webhooks.

## Scale & cost model

- **Scale:** handled by Stripe. Plan around the API rate limits, and request higher limits well in advance (the docs suggest about 6 weeks).
- **Cost:** per-transaction fees vary by country and method. There is no setup or monthly fee for standard pricing, and custom pricing is available at volume.

## Alternatives

- [[sepay]]: choose it in Vietnam for VND bank transfers via VietQR that settle directly into your own bank account, with low quota-based pricing.
