# Status

_Last updated: 2026-12-04. Keep this under ~60 lines. Replace stale lines; don't append a diary._

## Phase
**M0 Foundation: mostly done, not yet committed.** Spec in `docs/01–09`; plan in `docs/10-implementation-plan.md` (MVP = M0–M4 at $0 LLM spend). Git repo initialised locally (`main`), **no commits yet, no GitHub remote yet.**

## Done
- Design docs 01–10; decision log D1–D30. All questions resolved except **Q5 (hosting)**.
- 10 diagrams generated from `docs/diagrams/render.py`.
- Agent setup: `AGENTS.md` + adapters; shared memory; skills.
- **M0-1:** `git init -b main` (local only).
- **M0-2:** `pyproject.toml` (hatchling, extras `[server]`/`[ingest]`, `kb` script), `src/` skeleton for `kbcore`/`kbserver`/`kbingest`/`kbcli`, ruff/mypy (strict)/pytest config, smoke tests (6 pass locally).
- **M0-3:** import-linter contracts in `pyproject.toml` (not yet run: needs CI).
- **M0-4:** `.github/workflows/ci.yml` (no secrets) + `dependabot.yml` (not yet run: needs a GitHub remote).
- **M0-5:** `LICENSE` (Apache-2.0) and `LICENSE-CONTENT` (CC BY 4.0), canonical texts.
- **M0-6:** `AGENTS.md` commands updated.
- **M2-0 (partial):** FTS5 with `unicode61 remove_diacritics 2` works on Windows Python 3.12 (Vietnamese "toán" matches "toan"); still to check on the CI image.

## Open / blocked
- **Q5 hosting:** undecided (the Cloud Run lean was not accepted). Needed by M4-6.
- **First commit + GitHub repo:** waiting for the maintainer (agents don't commit or push unless asked).
- **`uv.lock`:** not generated (uv isn't installed locally, to save disk). Generate it with `uv lock` where uv exists, commit it, then switch CI to `uv sync --locked`.
- **CODEOWNERS:** needs the maintainer's GitHub handle.
- **Not yet verified:** ruff, mypy and lint-imports have never run (only in CI). Expect small fixes on the first CI run.

## Next steps (task IDs from docs/10)
1. Maintainer: first commit, push to GitHub, enable private vulnerability reporting + branch protection; fix anything the first CI run flags.
2. **M1-1 → M1-3** (needs the maintainer): `scope.md`, `kb/vocab/taxonomy.yaml`, facet vocab for ~5 categories.
3. **M2-1 → M2-3:** Pydantic models, vocab loader, KB loader (frontmatter parsed with PyYAML; no python-frontmatter dependency).

## In progress
- Nothing.

## Local environment note
- The maintainer's machine is low on disk space: don't install new Python packages locally. Use an existing env for `python -m pytest`; ruff, mypy and import-linter run in CI.
