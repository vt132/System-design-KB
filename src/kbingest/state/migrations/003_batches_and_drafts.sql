-- Batch LLM jobs and the stub drafts they produce (docs/04 §4.4, docs/10 M6-3).

CREATE TABLE llm_batches (
    id             INTEGER PRIMARY KEY,
    job_name       TEXT,               -- provider job id; NULL until the job is created
    task           TEXT NOT NULL,
    queue          TEXT NOT NULL,
    model          TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    ledger_id      INTEGER REFERENCES ledger(id),
    state          TEXT NOT NULL,      -- submitting | submitted | collected | failed
    requests       INTEGER NOT NULL,
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL,
    error          TEXT
);

-- One row per request in a batch: the request key echoed back by the provider -> subject.
CREATE TABLE llm_batch_items (
    batch_id   INTEGER NOT NULL REFERENCES llm_batches(id),
    key        TEXT NOT NULL,
    subject    TEXT NOT NULL,          -- e.g. the candidate key
    suspicious TEXT NOT NULL DEFAULT '[]',  -- JSON: injection phrases flagged in the source (L1)
    PRIMARY KEY (batch_id, key)
);

-- Stub drafts from triage; M6-5 turns `draft` rows into a pull request.
CREATE TABLE drafts (
    subject       TEXT PRIMARY KEY,    -- candidate key; the latest triage wins
    entry_id      TEXT NOT NULL,
    category      TEXT NOT NULL,
    rel_path      TEXT NOT NULL,       -- where the file goes under kb/
    text          TEXT NOT NULL,       -- the entry file (frontmatter + body)
    status        TEXT NOT NULL,       -- draft | quarantined | rejected
    reasons       TEXT NOT NULL,       -- JSON list
    llm_output_id INTEGER REFERENCES llm_outputs(id),
    created_at    TEXT NOT NULL
);
