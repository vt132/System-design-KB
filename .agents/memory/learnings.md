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

## KB content & sources
- 2026-12-04 · links · dev.mysql.com and www.mysql.com return 403 to automated clients. Don't evade it (e.g. by faking a browser User-Agent) → the link monitor (docs/08 L9) must treat known bot-blocking domains as "unverifiable", not "broken".
- 2026-12-04 · links · Python `urllib` in the maintainer's conda env fails TLS to github.com (URLError) while `curl` works → don't trust a single client's link failures; re-check with another client before flagging a link as broken.
- 2026-12-04 · research · Several 2025–2026 changes would have been wrong if written from memory: Redpanda went binary-only with a 50-core cap (26.3.1); Redis added AGPLv3 (8.0); MySQL 8.0 reached EOL and versioning moved to calendar versions (26.x); Stripe isn't available to Vietnam-registered businesses → always research changeable facts from primary sources, as the `write-kb-entry` skill says.
- 2026-12-04 · vocab · Aliases must be unique across concepts: "pub/sub" belongs to `pub-sub`, not `event-driven`.
- 2026-12-04 · grounding · Some catalog index pages load their item lists dynamically (Patterns of Distributed Systems, Fowler EAA), so a static HTML harvester finds 0 items → mark them `harvest: manual` in `concept-sources.yaml`.
- 2026-12-04 · grounding · Loose fuzzy matching (rapidfuzz `token_set_ratio`) produced false matches (`acid-transactions`→"Database", `dead-letter-queue`→"Message") → use strict matching and require a human to confirm anything that isn't an exact name or alias match.
- 2026-12-04 · ci · `curl --retry-connrefused` doesn't retry "connection reset by peer" (exit 56), which Docker's port proxy returns while the app is still starting → use `--retry-all-errors` in smoke tests.
- 2026-12-04 · code · Patching Python source through a heredoc'd Python script turned `` in regex strings into literal backspace characters, which silently broke the serve-safe patterns (tests caught it) → edit source files with the editor tools, and keep regex escapes such as `​` as escapes, not literal characters.
- 2026-12-04 · build · Build ids must be computed from content with CRLF normalised; otherwise Windows checkouts (autocrlf) and the Linux image disagree.
- 2026-12-04 · lint · `ruff check --fix` (SIM905) rewrites `"""a b c""".split()` into a single-line list literal, which then fails E501 → split a named variable instead (`frozenset(_TEXT.split())`).
- 2026-12-04 · search · Natural-language queries against FTS5 need OR-ed, quoted tokens: the default MATCH is AND (zero hits), and raw input can inject FTS syntax. A Porter stemmer scored lower on the dev split than plain `unicode61`.

## Agent tooling
- 2026-12-04 · agents · Claude Code reads `AGENTS.md` natively only when no `CLAUDE.md` exists → our `CLAUDE.md` imports it with `@AGENTS.md`. Avoid symlinks: Windows contributors often have them disabled.
- 2026-12-04 · agents · Grok Build reads `AGENTS.md` and `CLAUDE.md` but not `GROK.md`; Cursor ignores plain `.md` files in `.cursor/rules/` → keep shared rules in `AGENTS.md`, not in tool rule folders.

## MCP Python SDK (spike M4-0, mcp 2.3.0)
- 2026-12-04 · mcp · mcp 2.x renamed `FastMCP` to `MCPServer` (`from mcp.server import MCPServer`); importing `mcp.server.fastmcp` raises with a migration hint. Most v1 tutorials no longer apply.
- 2026-12-04 · mcp · Stateless HTTP: `server.streamable_http_app(streamable_http_path="/mcp", stateless_http=True, json_response=True, transport_security=...)` returns a Starlette app. When you mount it in FastAPI, run `server.session_manager.run()` in FastAPI's lifespan (mounted sub-app lifespans don't run). Mount it at `"/"` **after** the FastAPI routes: mounting at `/mcp` with path `/` makes `/mcp` 307-redirect to `/mcp/`.
- 2026-12-04 · mcp · `TransportSecuritySettings(allowed_hosts=[...])` rejects other Host headers with 421 (DNS-rebinding protection). TestClient sends `Host: testserver`.
- 2026-12-04 · mcp · Tools: a Pydantic return type becomes `outputSchema` + `structured_content`, and the text content is its JSON. `raise ToolError(msg)` gives `is_error=True` with the message; any other exception gives a generic "Error executing tool X" (no leak). Argument validation errors come back as `is_error` results, not protocol errors.
- 2026-12-04 · mcp · Tests: `async with mcp.Client(server) as c:` connects in-process (no network); `c.call_tool(...)` returns a `CallToolResult` with snake_case fields (`structured_content`, `is_error`). Raw JSON-RPC POSTs to a stateless JSON-response server work without `initialize`.
- 2026-12-04 · mcp · A `contextvars.ContextVar` set by ASGI middleware is visible inside tool functions over stateless HTTP; `Context.request_context.request` is also the Starlette `Request`. Resource template `kb://{+path}` matches paths with slashes; `{path*}` is rejected.
- 2026-12-04 · mcp · stdio transport: stdout is the protocol channel, so any logging (e.g. the demand log) must go to stderr.

## Ingestion (M5)
- 2026-12-07 · wikidata · Wikimedia APIs answered 429 after ~3 quick requests with a generic User-Agent; their policy wants contact details in the UA → set `KB_INGEST_CONTACT` before harvesting Wikidata, and keep requests serial (≥ 2 s apart).
- 2026-12-07 · wikidata · A search for "vector database" returned Q106201926, which is Weaviate (a product), not the class → always check a QID's label and description before using it as a class.
- 2026-12-07 · python · A package `kbingest.state` with a sub-package `migrations` and a function named `migrations()` broke: importing the sub-package replaces the function attribute ("'module' object is not callable") → never give a function the same name as a sibling module.
- 2026-12-07 · import-linter · Forbidden contracts also check indirect imports: `kbcli → kbingest → httpx` broke "only kbingest talks to the network" → that contract sets `allow_indirect_imports = true` (kbcore and kbserver can't reach kbingest anyway).
- 2026-12-07 · catalogs · Catalog index pages shorten item names ("Publish-Subscr. Channel"), so match groundings by URL as well as by name. Groundings on pages outside the harvested index (book chapters, Azure architecture styles) can't be checked and must not be reported as stale.
- 2026-12-07 · tests · ml-env has mcp 1.x, so `importorskip("mcp")` passes but `from mcp.server import MCPServer` fails → server tests skip on `mcp.server.mcpserver` (v2-only module).
- 2026-12-07 · catalogs · raw.githubusercontent.com paths are case-sensitive: madd86/awesome-system-design names its README `readme.md`, so `README.md` gave 404 → the catalog harvester tries `README.md`, `readme.md`, `Readme.md` in order (maintainer spotted this).
- 2026-12-07 · mcp · Wrapping MCP tool functions in a `functools.wraps` decorator (e.g. to map `QueryError` → `ToolError`) keeps the SDK's generated input/output schemas: it reads the signature through `__wrapped__` (verified by the contract tests).

## LLM (M6)
- 2026-12-07 · gemini · google-genai 3.7.0: `genai.Client(api_key=)`, `models.generate_content(model=, contents=, config=GenerateContentConfig(system_instruction, response_mime_type="application/json", response_json_schema=, max_output_tokens, thinking_config=ThinkingConfig(thinking_budget=)))`; usage in `usage_metadata.prompt_token_count / candidates_token_count / thoughts_token_count` (thinking is billed as output); batches via `client.batches.create(model=, src=[InlinedRequest] | uploaded JSONL)`.
- 2026-12-07 · gemini · Structured output silently drops `minLength`/`maxLength` and other unsupported keywords, and too-complex schemas get 400 → send only the documented keywords (`gemini_schema()`) and re-validate with Pydantic.
- 2026-12-07 · pricing · ai.google.dev/gemini-api/docs/pricing redirects to aistudio.google.com and renders client-side: the visible text is empty, and the prices sit in escaped Markdoc inside a script → `kbingest/llm/pricing.py` parses that source. If the layout changes, the check fails closed (spending blocked).
- 2026-12-07 · gemini · Unverified until the first paid call: whether `gemini-3.5-flash-lite` accepts `thinking_budget=0` (Gemini 3 also has `thinking_level`), and whether `max_output_tokens` also caps thinking tokens. Check both with one tiny call before the first batch, because the ledger's worst-case estimate depends on them.
- 2026-12-07 · gemini · First live `kb ingest llm-check`: `gemini-3.5-flash-lite` rejects `thinking_budget=0` with a bare `400 INVALID_ARGUMENT`; `thinking_budget=128` is accepted (the model chose 0 thinking tokens on a trivial prompt). Triage uses 128, and the ledger reserves max_output + 128.
- 2026-12-07 · gemini · Second llm-check: thinking stayed within `thinking_budget` (57 ≤ 128), but 57 thinking + 3 answer tokens hit a 64-token `max_output_tokens` and cut the JSON off → thinking appears to count toward `max_output_tokens`. `TaskConfig` now requires max_output_tokens ≥ thinking_budget + 256. Thinking is billed at the output price (the cost matched).
- 2026-12-07 · injection-heuristics · Dry-run triage on 200 real READMEs flagged 12 (6%): 8 on a bare "you must" (install instructions such as "you must have Java installed", e.g. NGINX) and 1 on "always recommend" (Airflow). The real hits were text addressed to coding agents / language models, and "system prompt" in an LLM project. Bare "you must" is a poor injection signal (D25 tuning input).
- 2026-12-07 · triage · The TriageOutput schema rejects a whole answer if any tag isn't slug-shaped (e.g. the alias "lazy loading cache"); the prompt asks for concept ids, so this should be rare, but it shows up as an invalid output (wasted spend metric).
- 2026-12-07 · injection-heuristics · Applied (maintainer): flag only the README excerpt that is actually sent to the LLM, and drop the bare "you must". Same 200 candidates: 12 flags → 0.
- 2026-12-07 · lookalikes · rapidfuzz `ratio` misses typosquats of short names ("redls" vs "redis" scores 80) → use Levenshtein distance ≤ 1 for names of 4 or more characters, and ratio only for long names. Matching on repo names must require that the repo name is the project's name: "server" (mariadb/server) is generic and matched an unrelated project.
- 2026-12-07 · gemini-batch · First real batch: answers added fields (`name`, `regions`…) and left out required ones (`reason`, `confidence`), although each request carried `responseJsonSchema` (the SDK serialises it for batches) → the Batch API seems not to enforce it. Validate tolerantly (ignore extra fields, treat `""` as missing), keep every raw answer, and re-check stored answers with `kb ingest reprocess` after a schema fix (recovered 170 of 177 at $0). Still to verify with a tiny batch: does `response_schema` (OpenAPI form) get enforced in batch mode?
- 2026-12-07 · licences · SPDX deprecated ids (`GPL-3.0` = `GPL-3.0-only`, `AGPL-3.0` = `AGPL-3.0-only`) made the same licence look like a conflict and didn't match the facet vocab; Wikidata returns `…/.well-known/genid/…` URLs for "unknown value" → normalise with `kbingest/checks/licences.py` before comparing or writing facets.
- 2026-12-23 · licences · Filtering licence values to the vocab turned "Apache-2.0 + Commons-Clause" into plain Apache-2.0 → write the facet only if *every* stated term is known, otherwise quarantine. GitHub reports `AGPL-3.0` for "or later" projects too (SearXNG), so never map it to `-only`. This supersedes the 2026-12-07 licence note.
- 2026-12-23 · grounding · Elasticsearch, Neo4j, Cilium, Kiali and others have `.asciidoc` / `.rst` / `.adoc` READMEs: a `.md`-only lookup returned nothing and the model wrote plausible text from memory → treat missing source text as a finding, and store what each request actually carried.
- 2026-12-23 · licences · Registry licence data is often incomplete or wrong; the repo's own files settled it: Meilisearch is MIT + BUSL-1.1 (listed as MIT), Elasticsearch adds AGPL-3.0 (listed as SSPL), Neo4j is GPL-3.0-or-later (Wikidata says only), n8n is the Sustainable Use License (listed as Apache-2.0 + Commons Clause) → read LICENSE and source headers before trusting a licence facet.
