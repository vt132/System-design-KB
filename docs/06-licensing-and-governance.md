# 06: Licensing & Governance

The KB is intended to be **public**. These rules apply from day one so nothing has to be cleaned up later. *This is not legal advice. Review before the first public release.*

## 6.1 Outbound licenses (what we publish)

| Part | License | File |
|---|---|---|
| Code (`kbcore`, `kbserver`, `kbingest`) | **Apache-2.0** (D21) | `LICENSE` |
| Content (`kb/`) | **CC BY 4.0** (D20) | `LICENSE-CONTENT` |
| Contributions | Inbound = outbound: contributions are accepted under the same licenses. Optional DCO sign-off | `CONTRIBUTING.md` |

## 6.2 Inbound rules (how sources may be used)

1. **Facts are not copyrightable; wording is.** Versions, licenses, features and limits may be stated. Text from docs may not be reused.
2. **Write in our own words.** LLM workers extract facts and then write the card. They never paraphrase paragraphs.
3. **Provenance quotes stay private.** Verification quotes live in the ingestion cache, which is never published. Public entries carry only source URLs and `retrieved` / `as_of` dates.
4. **Track each source's license.** The ingestion source config records `source_license` per source. Some docs are openly licensed (e.g. Kubernetes docs CC BY 4.0, MDN CC BY-SA); most vendor docs are not.
5. **Registries and lists are for discovery only.** Using awesome-lists, landscapes and registries to learn that something exists is fine. Their descriptions are not republished. Wikidata (CC0) data can be reused freely.
6. **Crawl politely.** Use APIs first; respect robots.txt and site terms; rate-limit per host; use a generic user agent that identifies the project URL (no personal details).
7. **LLM provider terms.** Check Gemini API terms on output ownership and on free-tier data use before relying on them.

## 6.3 Public-reference hygiene

- **Trademarks:** product names are used only to describe the products. No logos. A "not affiliated with any vendor" notice in the README.
- **Freshness:** every fact that can change carries an `as_of` date. Prefer **pricing models** ("per-transaction %, no monthly fee") to exact prices.
- **Disclaimer:** site-wide notice that entries may be outdated or wrong, plus the `level`, `reviewed` and `as_of` signals on every entry.

## 6.4 Inclusion policy (draft for `CONTRIBUTING.md`)

An entry is included if it is within `scope.md` and at least one of these is true:
- it is actively maintained and has evidence of real adoption (from multiple independent sources), or
- it fills a clear niche or regional need that the KB doesn't otherwise cover.

Entries must use neutral wording. **Marketing language is rejected.** Vendor-submitted PRs follow the same rules and the same template as everything else. The automated triage prompt applies the same policy.

## 6.5 Corrections

- GitHub issue templates: "fact is wrong", "fact is outdated", "missing component", "missing concept".
- Issues labelled as corrections go into the UPDATE queue with high priority.

## 6.6 Security & integrity

- **`SECURITY.md`**: a private channel for reporting poisoned or malicious entries. A reported entry is quarantined while it's investigated.
- **`CODEOWNERS`**: `scope.md`, `vocab/`, the taxonomy, and identity, license and link fields require maintainer review.
- Contributor PRs are never auto-merged and are validated in CI without access to secrets.
- Full threat model and defences: [08](08-threat-model-and-poisoning.md).
