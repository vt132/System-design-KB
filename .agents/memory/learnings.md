# Learnings

Non-obvious gotchas that cost someone time, and how to fix them. Append one dated bullet per learning:
`- YYYY-MM-DD · area · what happened → what to do`. Don't repeat what code or docs already say. No secrets or machine-specific paths.

## Diagrams (Graphviz)
- 2026-12-04 · diagrams · Circled digits (①②③) came out as missing-glyph boxes in the rendered diagrams → use plain text ("1 ·"). Arrows (→), ×, ≥, › and … render fine.
- 2026-12-04 · diagrams · Clusters inherit the root graph's `label`, so the diagram title reappeared on every cluster → always set an explicit cluster label (`style_cluster()` does this).
- 2026-12-04 · diagrams · With `rankdir=LR`, invisible edges used to stack a legend vertically lay it out horizontally instead → use `rank=same` subgraphs to form rows, or switch the graph to `TB`.
- 2026-12-04 · diagrams · Mixed-axis layouts (components vs. concepts) drifted sideways → pin rows explicitly with `newrank=true` + `rank=same` groups.
- 2026-12-04 · diagrams · On Windows conda, `dot.exe` lives in `<env>/Library/bin`, which is only on PATH when the env is activated → `render.py` adds it automatically when run with that env's Python.

## Docker & dependencies
- 2026-12-04 · deps · You can regenerate `uv.lock` without installing uv locally by running uv in a throwaway container:
  `docker run --rm -v "<repo>:/app" -w /app python:3.12-slim-trixie sh -c "pip install -q uv==<pinned version from the Dockerfile> && UV_PYTHON_DOWNLOADS=never uv lock"`.
- 2026-12-04 · docker · On Windows Git Bash, `docker run -v` with a Windows path gets mangled by MSYS path conversion → prefix the command with `MSYS_NO_PATHCONV=1`, or run it from PowerShell.
- 2026-12-04 · ci · The first CI runs failed only on `ruff format --check`. When the format step fails, CI skips mypy, lint-imports and tests, so other errors stay hidden → run `sh scripts/ci-in-docker.sh` before pushing; it runs every step and reports all failures.
- 2026-12-04 · ci · `pytest.importorskip(...)` before imports doesn't trigger E402 in ruff, so `# noqa: E402` there causes RUF100 (unused noqa) → leave it out.
- 2026-12-04 · docker · Runtime and builder stages must use the same Python base image: the venv copied from the builder points at `/usr/local/bin/python3.12`.

## Agent tooling
- 2026-12-04 · agents · Claude Code reads `AGENTS.md` natively only when no `CLAUDE.md` exists → our `CLAUDE.md` imports it with `@AGENTS.md`. Avoid symlinks: Windows contributors often have them disabled.
- 2026-12-04 · agents · Grok Build reads `AGENTS.md` and `CLAUDE.md` but not `GROK.md`; Cursor ignores plain `.md` files in `.cursor/rules/` → keep shared rules in `AGENTS.md`, not in tool rule folders.
