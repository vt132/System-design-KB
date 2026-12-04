# 03: Retrieval & Serving

## 3.1 Principle: no LLM at query time

The consumers are AI agents. They already know how to turn requirements into filters and write an answer. The server's job is **cheap, deterministic, well-described retrieval**. This puts all of the LLM budget into building the KB rather than querying it.

Query understanding that might otherwise need an LLM is **computed ahead of time** at build time:
- **Aliases** become a synonym dictionary ("EDA" → `event-driven`, "pub/sub" → `pub-sub`).
- **Keywords and abstracts** are indexed for BM25.
- **Facets** are normalized against the fixed lists of allowed values.

## 3.2 Retrieval mechanisms (all vectorless)

![How agents query the KB: an AI agent calls one of seven tools; each tool uses a deterministic mechanism (tree navigation, tag resolution, full-text search, facet filtering, graph traversal, section fetch), which reads a table in kb.sqlite.](images/query-paths.svg)

| Mechanism | How it works | Best for |
|---|---|---|
| **Tree navigation** | Walk the generated `_index.md` tree, which carries one-line abstracts | Exploring a domain ("what kinds of datastores exist?") |
| **Tag resolution** | Term → exact alias match → fuzzy match (`rapidfuzz`) → concept → linked entries | Keyword lookups ("outbox", "pub/sub") |
| **Full-text search** | SQLite FTS5 / BM25 over name, aliases, abstract, keywords, section text | Free-text queries |
| **Facet matching** | SQL filters and scoring over normalized facets | Constraint queries ("exactly-once broker, managed, VN region") |
| **Graph traversal** | Edges table (tags, relations, alternatives) | "What else / what instead / what does this need" |

## 3.3 Index schema (`kb.sqlite`, sketch)

```
entries(id PK, kind, category, level, reviewed, abstract, path, as_of, ...)
entries_fts(id, name, aliases, abstract, keywords, body)     -- FTS5, bm25
facets(entry_id, name, value)                                 -- normalized
facet_specs / facet_values(category, name, ...)               -- allowed facets per component category, inherited
aliases(term, entry_id, display)                              -- synonym dictionary
edges(src, dst, relation)                                     -- tag|requires|often-with|contrasts|alternative|link
sections(entry_id, name, text)                                -- for partial fetch
provenance(entry_id, type, url, retrieved, label)             -- sources and concept grounding
```

The exact DDL is `src/kbcore/index/schema.sql` (schema version 2). An entry's `as_of` is its `status.as_of`, or else the newest `retrieved` date among its sources (none for undated stubs).

## 3.4 MCP tool surface

Keep it to about 7 tools. Agents choose tools less reliably when there are many. The tool descriptions are what teach agents how to navigate the KB, so they deserve careful writing.

| Tool | Purpose |
|---|---|
| `kb_tree(path?, depth=1)` | Browse the components or concepts tree, with abstracts |
| `kb_tag(term)` | Resolve a keyword or alias to a concept summary, related concepts, and tagged components grouped by category |
| `kb_search(query, kind?, category?, tags?, facets?, limit?)` | BM25 search with filters. Returns ids, abstracts, level and score |
| `kb_get(id, sections?)` | Fetch a whole entry or only selected sections |
| `kb_compare(ids, facets?)` | Facet comparison table built from frontmatter |
| `kb_match(category, requirements)` | Rank the components in a category against facet constraints |
| `kb_related(id, relation?)` | Neighbours in the graph |

Every result includes `level`, `reviewed` and `as_of`, so the calling agent can weigh how trustworthy and how fresh it is. Every response also carries the index **build id**.

Behaviour of the query layer (`kbcore.query`, implemented in M3):
- **Free text** is split into words; common English function words are dropped, and the rest are OR-ed and ranked by BM25. Column weights: name 10, aliases 8, abstract 4, keywords 2, body 1. Tokenizer: `unicode61 remove_diacritics 2` (a Porter stemmer scored lower on the dev split).
- **Tags:** exact match on the id or any alias (case, `-`, `_` and spaces ignored), then a fuzzy match (rapidfuzz `ratio` ≥ 85). Concepts win over components when both match.
- **Filters are hard:** a category includes its subcategories; a list of facet values means "any of"; all given facets and tags must match. Unknown categories, facets, values, tags and relations are rejected with the allowed choices or close suggestions.
- **`kb_match`** takes `must` (hard filters; failures are listed per excluded entry) and `prefer` (score = share of preferences met). Ties go to curated > card > stub, then reviewed.
- **`kb_tree`** hides empty categories and, for a component category, lists its allowed facets and values, which are the inputs `kb_match` needs.

Entry content is returned inside a clear **"reference data, not instructions"** frame, and tool descriptions tell client agents to treat KB text as untrusted reference material. Quarantined entries are not served. See [08 §8.3 L8](08-threat-model-and-poisoning.md).

Entries are also exposed as MCP **resources** through one template, `kb://{+path}`: an entry file (`kb://components/data/kv/redis.md`), a category index (`kb://components/data/`) or `kb://llms.txt`. The served text starts with a one-line reference-data notice.

Every tool and REST response is wrapped as `{notice, result}`, where `notice` is the fixed reference-data framing. Tool errors (unknown id, facet, category, ...) come back as MCP tool errors (`isError`) or HTTP 400/404, with the allowed choices or close suggestions. All tools carry the MCP `readOnlyHint`.

## 3.5 Protocols and access

| Interface | For | Notes |
|---|---|---|
| **MCP, Streamable HTTP** | Remote agents | Current MCP standard for remote use (the older SSE transport is deprecated). Run **stateless**: the server is read-only, so it scales horizontally and can scale to zero |
| **MCP, stdio** | Local agents | Same server code, different transport |
| **REST + OpenAPI** | Agents without MCP (function-calling frameworks, scripts) | Same core functions as the MCP tools |
| **Static Markdown + `llms.txt`** | Agents that can only fetch web pages, and people | Raw entries and `_index.md` served at stable URLs |
| **Git clone / SQLite snapshot** | Offline use, local coding agents | The whole KB is small enough to clone and grep |

Not needed: **A2A**. That protocol is for agents talking to agents. The KB is a tool, not an agent.

**Auth:** bearer API keys plus rate limiting for v1. MCP's OAuth 2.1 flow is only needed for wide public access with per-user identity.
- Keys are created with `kb keygen <id>`. The server only stores `<id>:<sha256 of the key>` entries (`KB_API_KEYS`) and never logs keys or their hashes.
- When `KB_API_KEYS` is empty, auth is off. That is meant for local use only: any server that other machines can reach must set it.
- Every route except `/healthz`, `/version` and `/openapi.json` needs a valid key (otherwise 401).
- Rate limit: a token bucket per key, or per client IP when auth is off (`KB_RATE_LIMIT` requests per minute, 429 with `Retry-After` when exceeded). It is kept in memory, so with several instances the limit applies per instance.
- `/mcp` also checks the `Host` header against `KB_ALLOWED_HOSTS` (DNS-rebinding protection; 421 otherwise). The public host name must be added when deploying (M4-6).

**Caching:** responses are deterministic for each build, so the build id is the ETag of every GET response under `/api/`, `/raw/` and `/llms.txt`. `If-None-Match` with the current build id returns 304.

**Interfaces in code:** `kb serve` (HTTP: `/mcp`, `/api/v1/<tool>` as POST with the tool's arguments, `GET /api/v1/tree`, `GET /api/v1/entries/{id}`, `/raw/<path>`, `/llms.txt`) and `kb serve --stdio`. The server reads only `kb.sqlite`: entry files, generated `_index.md` files and `llms.txt` are stored in its `pages` table.

## 3.6 Demand logging

Every query is logged anonymously: tool, arguments, result count, and which ids were returned and fetched. This log drives growth (see [04](04-ingestion-and-growth.md)):
- **Zero-result searches and unresolved tags** → discovery tasks
- **Stubs that are fetched often** → promotion to `card`

Each query writes one JSON line (`event: kb_query`): `ts`, `interface` (mcp, rest, static or stdio), `client` (the API key id, `anonymous` or `stdio`), `tool`, `args`, `status` (ok, not_found, invalid, error), `result_count`, `ids`, `build_id` and `ms`. Lines go to stdout for HTTP and to stderr for stdio. Client IPs are never logged, and the HTTP access log is off.
