-- Ingestion state DB (docs/05 §5.3, docs/10 M5-1). Separate from the served kb.sqlite.
-- Timestamps are ISO-8601 UTC strings.

-- Conditional-request cache: one row per URL (ETag / Last-Modified, last body).
CREATE TABLE fetch_cache (
    url           TEXT PRIMARY KEY,
    status        INTEGER NOT NULL,
    etag          TEXT,
    last_modified TEXT,
    content_type  TEXT,
    body          BLOB NOT NULL,
    content_hash  TEXT NOT NULL,     -- sha256 of body
    fetched_at    TEXT NOT NULL,     -- last network contact (200 or 304)
    changed_at    TEXT NOT NULL      -- last time the body changed
);

CREATE TABLE harvest_runs (
    id          INTEGER PRIMARY KEY,
    source      TEXT NOT NULL,
    started_at  TEXT NOT NULL,
    finished_at TEXT,
    status      TEXT NOT NULL,       -- running | ok | failed
    mentions    INTEGER NOT NULL DEFAULT 0,
    error       TEXT
);

-- What one source said about one thing. Facts and names only; no descriptions (docs/06 §6.1).
CREATE TABLE mentions (
    source        TEXT NOT NULL,     -- cncf | awesome-selfhosted | wikidata | github
    source_key    TEXT NOT NULL,     -- stable id within the source
    name          TEXT NOT NULL,
    repo_url      TEXT,              -- normalised https://github.com/owner/repo
    homepage      TEXT,
    wikidata_qid  TEXT,
    category_hint TEXT,              -- the source's own category label
    kb_category   TEXT,              -- taxonomy path when the source query implies one
    license       TEXT,              -- SPDX id when the source gives one
    stars         INTEGER,
    created_at    TEXT,
    pushed_at     TEXT,
    last_release  TEXT,
    archived      INTEGER,
    fork          INTEGER,
    maturity      TEXT,              -- CNCF: sandbox | incubating | graduated | archived
    run_id        INTEGER NOT NULL REFERENCES harvest_runs(id),
    seen_at       TEXT NOT NULL,
    PRIMARY KEY (source, source_key)
);

-- Deduplicated candidates; rebuilt from mentions by `kb ingest score` (docs/04 §4.3).
CREATE TABLE candidates (
    key          TEXT PRIMARY KEY,   -- gh:owner/repo | wd:Q123 | web:host/path
    name         TEXT NOT NULL,
    repo_url     TEXT,
    homepage     TEXT,
    wikidata_qid TEXT,
    sources      TEXT NOT NULL,      -- JSON list of distinct sources
    source_count INTEGER NOT NULL,
    categories   TEXT NOT NULL,      -- JSON list of category hints
    kb_category  TEXT,
    stars        INTEGER,
    importance   REAL NOT NULL,
    in_kb        TEXT,               -- id of the existing KB entry with the same identity
    scored_at    TEXT NOT NULL
);
CREATE INDEX candidates_by_importance ON candidates (importance DESC);

-- Anchor-catalog items: names and URLs only (D31, docs/04 §4.1).
CREATE TABLE catalog_items (
    catalog    TEXT NOT NULL,
    item       TEXT NOT NULL,
    url        TEXT NOT NULL,
    first_seen TEXT NOT NULL,
    last_seen  TEXT NOT NULL,
    PRIMARY KEY (catalog, url, item)
);

-- Typed job queue and token ledger: used from M6 (docs/04 §4.7, docs/10 M6-1).
CREATE TABLE jobs (
    id         INTEGER PRIMARY KEY,
    kind       TEXT NOT NULL,
    payload    TEXT NOT NULL,        -- JSON
    status     TEXT NOT NULL,        -- queued | running | done | failed
    attempts   INTEGER NOT NULL DEFAULT 0,
    not_before TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE ledger (
    id             INTEGER PRIMARY KEY,
    ts             TEXT NOT NULL,
    queue          TEXT NOT NULL,
    model          TEXT NOT NULL,
    prompt_version TEXT,
    input_tokens   INTEGER NOT NULL,
    output_tokens  INTEGER NOT NULL,
    cost_usd       REAL NOT NULL
);
