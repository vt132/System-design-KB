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
    as_of          TEXT
);

CREATE TABLE aliases (
    term     TEXT NOT NULL,            -- lowercased id or alias
    entry_id TEXT NOT NULL REFERENCES entries(id),
    is_id    INTEGER NOT NULL,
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
