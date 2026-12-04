@AGENTS.md

## Claude Code notes

- All project rules live in `AGENTS.md` (imported above). Don't add project rules here; add them to `AGENTS.md` so every agent tool gets them.
- Skills are discovered from `.claude/skills/`. Those are pointer stubs: the canonical procedures are in `.agents/skills/`.
- Personal preferences go in `CLAUDE.local.md` (gitignored), not here.

## Model tiers in Claude Code (see "Model tiers & quota" in AGENTS.md)

| AGENTS.md tier | Claude Code `model` value |
|---|---|
| Small / fast | `haiku` |
| Standard (default for subagents) | `sonnet` |
| Frontier | `opus`, or `inherit` when the main session already runs it |

- **Always pass `model` explicitly** when spawning a subagent with the Agent tool. If you omit it, the subagent inherits the main session's model, which is usually the most expensive one.
- Prefer the predefined subagents in `.claude/agents/`, which have their model pinned:
  - `kb-researcher` (`sonnet`): source-checked facts for KB entries;
  - `repo-scout` (`haiku`): read-only search and test or link runs.
