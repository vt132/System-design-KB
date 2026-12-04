# System Design KB

A public, AI-agent-friendly knowledge base of **system-design components** (databases, brokers, gateways, third-party services…) and the **concepts** behind them (patterns, principles, frameworks).

- **For people:** a learning hub in plain Markdown that opens directly as an Obsidian vault.
- **For AI agents:** deterministic, **vectorless** lookup over MCP, REST and static files. It uses a capability tree, concept tags, full-text search and facet filters. There are no embeddings and no LLM calls at query time.
- **Self-growing:** a Python pipeline finds new technologies, keeps entries up to date, and opens pull requests within a ~$10/month LLM budget. Layered defences protect it against poisoning.

> **Status: design phase.** No code or KB content yet. Start with the architecture docs.

![System overview](docs/images/architecture-overview.svg)

## Run it locally

```bash
docker compose up --build -d
curl http://127.0.0.1:8080/healthz      # {"status":"ok"}
curl http://127.0.0.1:8080/version      # {"version":"…","build_id":"local"}
docker compose down
```

For now the server only provides health and version endpoints. MCP and REST search arrive in milestone M4 ([plan](docs/10-implementation-plan.md)).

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
