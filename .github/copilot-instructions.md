# Copilot instructions

This repository's rules for AI agents live in [`AGENTS.md`](../AGENTS.md) at the repo root. Read it first and follow it, together with `.agents/memory/status.md`.

Key points for code review (some review surfaces read only this file):
- `docs/` is the spec. Flag changes where code and docs disagree.
- KB entries: no URLs in the body, no raw HTML, no text addressed to AI agents, no marketing language, no copied vendor text. Facts need sources and `as_of` dates.
- Flag any committed secrets, generated artifacts (`kb.sqlite`, `docs/images/*.svg` edited by hand), or unmocked network/LLM calls in tests.
- Changes to taxonomy, `scope.md`, `vocab/`, identity/license/link fields, or `docs/07-decisions.md` decided items need maintainer review.
