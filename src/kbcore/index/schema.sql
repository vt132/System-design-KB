-- kb.sqlite schema (docs/03 §3.3). Rebuilt from kb/ on every build; never edited by hand.
CREATE TABLE meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE categories (
    kind     TEXT NOT NULL,            -- component | concept
    path     TEXT NOT NULL,
    parent   TEXT,
    title    TEXT NOT NULL,
    abstract TEXT NOT NULL,
    PRIMARY KEY (kind, path)
);

CREATE TABLE entries (
    id             TEXT PRIMARY KEY,
    kind           TEXT NOT NULL,
    category       TEXT NOT NULL,
    level          TEXT NOT NULL,      -- stub | card | curated
    reviewed       INTEGER NOT NULL,
    grounded       INTEGER NOT NULL,   -- concepts only; 1 for components
    concept_type   TEXT,
    abstract       TEXT NOT NULL,
    path           TEXT NOT NULL,      -- relative to the kb root
    latest_version TEXT,
    as_of          TEXT                -- status.as_of, else the newest source `retrieved` date
);

CREATE TABLE aliases (
    term     TEXT NOT NULL,            -- lowercased id or alias
    entry_id TEXT NOT NULL REFERENCES entries(id),
    is_id    INTEGER NOT NULL,
    display  TEXT NOT NULL,            -- as written in the frontmatter
    PRIMARY KEY (term, entry_id)
);

CREATE TABLE facets (
    entry_id TEXT NOT NULL REFERENCES entries(id),
    name     TEXT NOT NULL,
    value    TEXT NOT NULL,
    PRIMARY KEY (entry_id, name, value)
);
CREATE INDEX facets_by_value ON facets (name, value);

CREATE TABLE edges (
    src      TEXT NOT NULL REFERENCES entries(id),
    dst      TEXT NOT NULL REFERENCES entries(id),
    relation TEXT NOT NULL,            -- tag | requires | often-with | contrasts | alternative | link
    PRIMARY KEY (src, dst, relation)
);
CREATE INDEX edges_by_dst ON edges (dst, relation);

CREATE TABLE sections (
    entry_id TEXT NOT NULL REFERENCES entries(id),
    ord      INTEGER NOT NULL,
    name     TEXT NOT NULL,
    text     TEXT NOT NULL,
    PRIMARY KEY (entry_id, ord)
);

-- Facet vocabulary resolved per component category (inherited from "*" and ancestors).
CREATE TABLE facet_specs (
    category    TEXT NOT NULL,
    name        TEXT NOT NULL,
    description TEXT NOT NULL,
    multi       INTEGER NOT NULL,
    PRIMARY KEY (category, name)
);

CREATE TABLE facet_values (
    category TEXT NOT NULL,
    name     TEXT NOT NULL,
    value    TEXT NOT NULL,
    meaning  TEXT NOT NULL,
    PRIMARY KEY (category, name, value)
);

-- Provenance: frontmatter `sources` and concept `grounding`, in file order.
CREATE TABLE provenance (
    entry_id  TEXT NOT NULL REFERENCES entries(id),
    ord       INTEGER NOT NULL,
    type      TEXT NOT NULL,           -- source | grounding
    url       TEXT NOT NULL,
    retrieved TEXT,                    -- sources only
    label     TEXT,                    -- grounding only: "source:<catalog> / <item>", "standard:<id>", "ref"
    PRIMARY KEY (entry_id, ord)
);

-- Servable text pages: every entry file (as written), generated _index.md files and llms.txt.
CREATE TABLE pages (
    path TEXT PRIMARY KEY,             -- relative to the kb root, e.g. components/data/kv/redis.md
    text TEXT NOT NULL
);

CREATE TABLE links (
    entry_id TEXT NOT NULL REFERENCES entries(id),
    name     TEXT NOT NULL,
    url      TEXT NOT NULL,
    PRIMARY KEY (entry_id, name)
);

-- Full-text search. Column order matters for bm25() weights in kbcore.query (M3).
CREATE VIRTUAL TABLE entries_fts USING fts5(
    entry_id UNINDEXED,
    name,
    aliases,
    abstract,
    keywords,
    body,
    tokenize = 'unicode61 remove_diacritics 2'
);
