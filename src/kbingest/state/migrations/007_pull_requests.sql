-- Pull requests opened from triage batches (docs/08 L6, docs/10 M6-5). The row is written before
-- the branch exists, with everything needed to finish, so an interrupted run is completed instead
-- of opening a second PR. `number` is NULL until the PR is known to exist.
CREATE TABLE pull_requests (
    id         INTEGER PRIMARY KEY,
    batch_id   INTEGER NOT NULL REFERENCES llm_batches(id),
    repo       TEXT NOT NULL,           -- owner/name
    base       TEXT NOT NULL,           -- target branch
    branch     TEXT NOT NULL UNIQUE,
    commit_sha TEXT NOT NULL,
    risk       TEXT NOT NULL,           -- the class at creation, for the record only
    title      TEXT NOT NULL,
    body       TEXT NOT NULL,
    number     INTEGER,
    url        TEXT,
    created_at TEXT NOT NULL
);

-- Which candidates a PR proposed: they are not proposed again, also when the PR was closed.
CREATE TABLE pull_request_items (
    pr_id   INTEGER NOT NULL REFERENCES pull_requests(id) ON DELETE CASCADE,
    subject TEXT NOT NULL,
    PRIMARY KEY (pr_id, subject)
);
