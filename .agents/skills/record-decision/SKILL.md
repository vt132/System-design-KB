---
name: record-decision
description: Record, propose or supersede a design decision or open question in docs/07-decisions.md. Use when a design choice is made or needed, when a change conflicts with a decided item, or when resolving an open question.
---

# Record a decision

The decision log is `docs/07-decisions.md`: a **Decided** table (D1, D2, …) and an **Open questions** table (Q1, Q2, …).

## Rules
- **Only the maintainer decides.** Agents may *propose*: add an open question, or draft a decision marked `(proposed)`. Don't mark it decided without explicit approval in the conversation or PR.
- **IDs are permanent.** Never renumber, reuse or delete rows.
- **Decided rows are append-only.** To change one, add a new row: `D{n} supersedes D{m}: …`. Then edit the old row only to append `(superseded by D{n})`.
- **Every decision has a rationale.** Explain why in one sentence, and link the doc section it affects.

## Steps
1. Read `docs/07-decisions.md`. Check the decision isn't already recorded or contradicted.
2. **New open question:** add a `Q{next}` row with the options and your suggested answer ("Current lean").
3. **Approved decision:** add a `D{next}` row. If it resolves a question, delete that `Q` row from the open table and mention its id in the decision ("resolves Q3").
4. **Update the affected docs** (`docs/01–09`) in the same change, so the spec matches the decision.
5. **Update `.agents/memory/status.md`** if the decision unblocks or changes next steps.
