# Security policy

## What to report privately

- **Poisoned or malicious KB content.** For example:
  - an entry that points to a lookalike or malicious package or domain;
  - text that tries to instruct AI agents;
  - a hijacked repo or homepage link;
  - deliberately false facts.
- Vulnerabilities in the KB code (`kbcore`, `kbserver`, `kbingest`) or the CI pipeline.
- Leaked credentials found anywhere in the repository or its history.

## How to report

Use GitHub's **"Report a vulnerability"** button (private vulnerability reporting) on this repository. **Don't open a public issue** for these reports.

Please include the entry id or file path, what is wrong, and a source or evidence if you have one.

## What happens next

- The affected entry is **quarantined**, so it isn't served, while the report is investigated.
- We aim to acknowledge reports within a few days.
- Fixes to content are made in a normal PR once the risk is removed. Code vulnerabilities are fixed before they are disclosed.

The threat model and defences are described in [`docs/08-threat-model-and-poisoning.md`](docs/08-threat-model-and-poisoning.md).
