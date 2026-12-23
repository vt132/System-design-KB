# Contributing

Thanks for helping build the System Design KB. This guide covers how to contribute, with or without an AI coding agent.

> **Project phase: building.** The architecture spec is in [`docs/`](docs/README.md); the code in `src/` implements it milestone by milestone. Current status and next steps: [`.agents/memory/status.md`](.agents/memory/status.md).

## Ways to contribute

- **Design feedback:** open an issue that references a doc section or a decision/question id from [`docs/07-decisions.md`](docs/07-decisions.md).
- **Code:** follow the package boundaries in [`docs/05`](docs/05-system-architecture.md).
- **KB entries:** follow the [`write-kb-entry`](.agents/skills/write-kb-entry/SKILL.md) procedure.
- **Corrections:** a fact is wrong or outdated → open an issue with the entry id and a source.
- **Security:** poisoned or malicious content, or a vulnerability → see [`SECURITY.md`](SECURITY.md). Don't open a public issue.

## Using an AI coding agent

Any agent is welcome. All of them read the same rules: **[`AGENTS.md`](AGENTS.md) is the single source of truth.** The tool-specific files only point to it.

| Tool | What it reads here | Setup needed |
|---|---|---|
| OpenAI Codex | `AGENTS.md` (nested `AGENTS.md` files win for their folder) | None |
| Claude Code | `CLAUDE.md`, which imports `AGENTS.md`; skills in `.claude/skills/` | None |
| GitHub Copilot | `AGENTS.md` + `.github/copilot-instructions.md` (code review) | None |
| Cursor / Grok Build | `AGENTS.md` | None |
| Google Antigravity | `AGENTS.md` | None |
| Gemini CLI (legacy) | `.gemini/settings.json` → `AGENTS.md` | None |
| Anything else | Point it at `AGENTS.md`, `.agents/memory/status.md` and `docs/README.md` | Manual |

_Tool behaviour was checked against vendor docs on 2026-12-04. These tools change quickly, so if yours behaves differently, fix the adapter file and add a note to `.agents/memory/learnings.md`._

### Your responsibilities when using an agent
- **You are accountable for everything your agent produces.** Read the full diff before you open a PR.
- **Never paste secrets** into an agent or commit them. `.env` files are gitignored and denied to Claude Code by `.claude/settings.json`.
- **KB facts must be verifiable.** Agents make up versions, limits and licenses. Check them against the sources listed in the entry.
- **Say how you used AI** in the PR (checkbox below). It helps reviewers.
- **Keep shared memory current:** update `.agents/memory/status.md` when you change project state, and add non-obvious gotchas to `learnings.md`. Don't keep project knowledge only in your agent's private memory.
- **Don't add one-tool-only instructions to `AGENTS.md`.** Put them in that tool's adapter file.

## Workflow

1. **Discuss first** for anything that touches a decided item (D\*), the taxonomy, `scope.md`, vocab or budget. See "Ask the maintainer first" in `AGENTS.md`.
2. Branch from `main`. Keep each PR small and focused.
3. If code and docs disagree, update `docs/` in the same PR.
4. Fill in the PR checklist:

```markdown
- [ ] Linked doc section / decision / issue:
- [ ] Docs updated if behaviour or design changed
- [ ] KB entries: sources + as_of for every key fact; serve-safe checklist passed
- [ ] No secrets, personal data or generated artifacts committed
- [ ] Tests pass offline (LLM and network calls mocked)
- [ ] Every new test would fail on a real bug (no coverage-only tests; see `AGENTS.md`)
- [ ] AI assistance: none / drafted with <tool> and reviewed by me
```

## Content rules (summary)

The full rules are in [`docs/06`](docs/06-licensing-and-governance.md) and [`docs/08`](docs/08-threat-model-and-poisoning.md).
- Write in your own words from facts. Never copy vendor text.
- Every changeable fact needs a source and an `as_of` date. Prefer pricing models to exact prices.
- Neutral tone. **No marketing language.** Vendor-submitted entries follow the same rules.
- Links go only in frontmatter `links` / `sources`. No raw HTML, and no text addressed to AI agents.

### Inclusion policy (draft)
An entry is included if it is within `scope.md` and either:
- it is actively maintained, with evidence of real adoption from multiple independent sources; or
- it fills a clear niche or regional need the KB doesn't otherwise cover.

## Licensing

Code is licensed under [Apache-2.0](LICENSE) and `kb/` content under [CC BY 4.0](LICENSE-CONTENT) (decisions D20/D21 in [`docs/07`](docs/07-decisions.md)). Contributions are accepted under the same licenses as the project (inbound = outbound).

## Code of conduct

Be respectful and assume good faith. Critique ideas, not people.
