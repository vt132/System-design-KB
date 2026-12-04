---
id: sepay
kind: component
level: card
reviewed: true
category: payment/gateway
abstract: Vietnamese service that detects bank transfers (VietQR / virtual accounts) on the merchant's own bank account and notifies your system by webhook; also offers a hosted gateway for QR and cards.
aliases:
- SePay
- SePay.vn
tags:
- webhooks
- idempotency
- reconciliation
facets:
  delivery_model: [saas]
  license: [proprietary]
  license_class: [proprietary]
  maintenance: active
  regions: [VN]
  payment_methods: [qr_bank_transfer, bank_transfer, cards]
  integration: [hosted_checkout, rest_api, webhooks, sdk]
  pricing_model: [subscription, free_tier, percent_per_transaction, fixed_per_transaction]
  features: [refunds, invoicing]
status:
  latest_version: User API v2
  as_of: 2026-12-04
links:
  homepage: https://sepay.vn/
  docs: https://developer.sepay.vn/
  user_guide: https://docs.sepay.vn/
  changelog: https://developer.sepay.vn/vi/changelog
  pricing: https://sepay.vn/bang-gia.html
  status: https://sepay.vn/status
  sdks: https://github.com/sepayvn
sources:
- {url: https://sepay.vn/gioi-thieu.html, retrieved: 2026-12-04}
- {url: https://sepay.vn/ngan-hang.html, retrieved: 2026-12-04}
- {url: https://sepay.vn/bang-gia.html, retrieved: 2026-12-04}
- {url: https://sepay.vn/cong-thanh-toan-the-quoc-te.html, retrieved: 2026-12-04}
- {url: https://developer.sepay.vn/vi/sepay-webhooks/tai-khoan-ngan-hang, retrieved: 2026-12-04}
- {url: https://developer.sepay.vn/vi/sepay-webhooks/cau-hinh-ma-thanh-toan, retrieved: 2026-12-04}
- {url: https://developer.sepay.vn/vi/sepay-webhooks/tich-hop-webhook, retrieved: 2026-12-04}
- {url: https://developer.sepay.vn/vi/sepay-webhooks/xac-thuc, retrieved: 2026-12-04}
- {url: https://developer.sepay.vn/vi/sepay-webhooks/xu-ly-loi, retrieved: 2026-12-04}
- {url: https://developer.sepay.vn/vi/cong-thanh-toan/gioi-thieu, retrieved: 2026-12-04}
- {url: https://developer.sepay.vn/vi/cong-thanh-toan/IPN, retrieved: 2026-12-04}
- {url: https://developer.sepay.vn/vi/sepay-api/v2/gioi-thieu, retrieved: 2026-12-04}
- {url: https://developer.sepay.vn/vi/tien-ich-khac/test-mode, retrieved: 2026-12-04}
- {url: https://sepay.vn/status, retrieved: 2026-12-04}
alternatives:
- stripe
---

## What it is

SePay is a Vietnamese SaaS service (SePay JSC, Ho Chi Minh City). It works in two ways:
- **Bank-transfer detection:** the merchant links **its own bank account** to SePay, through the bank's API or an SMS connection. SePay detects incoming transfers, matches them to orders by a payment code in the transfer note or by a virtual account, and sends a webhook to your system. **Money goes straight into the merchant's account; SePay never holds it.**
- **Hosted payment gateway** (since October 2025): a checkout page for VietQR / NAPAS QR, plus Visa, Mastercard and JCB cards through a partnership with VPBank and Mastercard.

## Best fit / niches

- Vietnamese e-commerce, SaaS and services collecting VND by bank transfer or VietQR, the dominant way to pay online in Vietnam.
- Small and mid-sized merchants who want instant order confirmation without a card-acquiring contract.
- Back-office automation: matching incoming payments to invoices, plus an e-invoice API.

## Avoid when

- You sell cross-border, need several currencies, or need recurring card billing. SePay is Vietnam-only (VND, Vietnamese banks), and no subscription, payout or marketplace features are documented.
- You need guaranteed real-time confirmation. Detection depends on each bank's connection, and the status page reports per-bank delays.
- You need confirmed regulatory status. Its site doesn't state whether it holds a State Bank of Vietnam intermediary-payment licence, so verify directly.

## Strengths

- **No float or settlement delay** for transfers: money settles directly into the merchant's bank account.
- **Signed webhooks:** HMAC-SHA256 (`X-SePay-Signature` over timestamp and body), or API key or OAuth2 options.
- **Low, quota-based pricing:** a free plan of 50 transactions per month, and paid plans from about 99,000–120,000 VND per month (as of 2026-12-04). Card payments are charged per transaction; SePay's own pages quote different card rates, so check the pricing page.
- An isolated test mode (since May 2026), a REST API v2 and official SDKs (PHP and Node.js, MIT-licensed).

## Weaknesses

- **Depends on banks:** supported banks and the features available per account type vary. Some accounts only receive through virtual accounts.
- **Matching is fragile:** matching on the transfer note fails when customers mistype or omit the payment code. Use a virtual account per order for reliable matching.
- **No API idempotency keys:** the docs recommend deduplicating webhooks by transaction id with a unique database constraint.
- **Low rate limit:** the User API v2 allows 3 requests per second (HTTP 429 beyond that).

## Operational gotchas

- **Retries stop quickly:** webhook retries run on a fixed schedule (8 attempts over about 33 minutes) and then stop. Later recovery is manual or through reconciliation, so poll the transactions API on a schedule ([[reconciliation]]).
- **Static QR has no webhook:** NAPAS static-QR transactions send no webhook at all (per the changelog), so polling is required for them.
- **Success response:** your endpoint must return HTTP 200 or 201 with `{"success": true}` within 30 seconds, or the delivery counts as failed.
- **Weak IPN authentication:** the gateway's IPN relies on an optional secret header, with no HMAC. Verify order state through the API before fulfilling.

## Scale & cost model

- **Volume:** limited by the plan's monthly transaction quota and the API rate limit, not by money volume.
- **Cost:** subscription tiers with a free plan. Overage beyond the quota is billed afterwards, and cards are charged per transaction.

## Alternatives

- [[stripe]]: choose it when your business is registered in a supported country and needs global card acceptance, subscriptions, marketplaces or multi-currency. It isn't available to Vietnam-registered businesses.
