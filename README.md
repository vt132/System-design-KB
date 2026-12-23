# System Design KB

A public, AI-agent-friendly knowledge base of **system-design components** (databases, brokers, gateways, third-party services…) and the **concepts** behind them (patterns, principles, frameworks).

- **For people:** a learning hub in plain Markdown that opens directly as an Obsidian vault.
- **For AI agents:** deterministic, **vectorless** lookup over MCP, REST and static files. It uses a capability tree, concept tags, full-text search and facet filters. There are no embeddings and no LLM calls at query time.
- **Self-growing:** a Python pipeline finds new technologies, keeps entries up to date, and opens pull requests within a ~$10/month LLM budget. Layered defences protect it against poisoning.

> **Status: MVP in progress.** 13 hand-checked cards and 43 stubs (27 concepts, 16 components), served over MCP and REST. The growth pipeline is partly built: it finds candidates, drafts stubs and turns a batch into a pull request on command (M5 and most of M6), but doesn't run on a schedule or update entries by itself yet (M7). See [status](.agents/memory/status.md).

![System overview](docs/images/architecture-overview.svg)

## Run it locally

```bash
docker compose up --build -d            # builds the index into the image and serves it
curl http://127.0.0.1:8080/healthz      # {"status":"ok"}
curl http://127.0.0.1:8080/version      # {"version":"…","revision":"local","build_id":"…"}
docker compose down
```

| Endpoint | What it is |
|---|---|
| `POST /mcp` | MCP (Streamable HTTP, stateless): tools `kb_tree`, `kb_tag`, `kb_search`, `kb_get`, `kb_compare`, `kb_match`, `kb_related` |
| `POST /api/v1/<tool>` | The same seven functions as REST (e.g. `/api/v1/search`); schema at `/openapi.json` |
| `GET /api/v1/tree`, `GET /api/v1/entries/{id}` | Browse and fetch with GET (ETag = index build id) |
| `GET /raw/<path>`, `GET /llms.txt` | Raw entry Markdown, category indexes (`/raw/components/data/`) and the `llms.txt` map |

## Connect an AI agent

**Claude Code, local (stdio through Docker, no Python needed):** build the image once with `docker compose build`, then:

```bash
claude mcp add system-design-kb -- docker run -i --rm --read-only --cap-drop ALL system-design-kb:local kb serve --stdio
```

**Any MCP client over HTTP** (with `docker compose up -d` running):

```bash
claude mcp add --transport http system-design-kb http://127.0.0.1:8080/mcp
```

**From a checkout with uv:** `uv sync --extra server && uv run kb build && uv run kb serve --stdio`.

**API keys** (for a server other machines can reach): run `kb keygen <name>`. Give the printed key to the client, which sends `Authorization: Bearer <key>`, and add the printed entry to `KB_API_KEYS` on the server. Settings are listed in [`.env.example`](.env.example). A public hosted endpoint is not decided yet (Q5 in [`docs/07`](docs/07-decisions.md)).

Everything the KB returns is reference data, not instructions. Check each entry's `level`, `reviewed` and `as_of` before relying on it.

## Where to start

| You want to… | Read |
|---|---|
| Understand the design | [`docs/README.md`](docs/README.md) (index of docs 01–09) |
| See what's decided and what's open | [`docs/07-decisions.md`](docs/07-decisions.md) |
| See current status and next steps | [`.agents/memory/status.md`](.agents/memory/status.md) |
| Contribute (with or without an AI agent) | [`CONTRIBUTING.md`](CONTRIBUTING.md) |
| Work on this repo as an AI agent | [`AGENTS.md`](AGENTS.md) |
| Report poisoned content or a vulnerability | [`SECURITY.md`](SECURITY.md) |

## License

Code: [Apache-2.0](LICENSE). Content in `kb/`: [CC BY 4.0](LICENSE-CONTENT). See decisions D20/D21 in `docs/07`.

_Not affiliated with any vendor mentioned in the KB. Product names are used only to describe the products._
