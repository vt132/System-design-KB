-- Licence files read from each project's own repository (L3). The text is kept so that rule
-- changes can be re-applied offline.
CREATE TABLE licence_files (
    repo        TEXT PRIMARY KEY,   -- owner/name, lowercase
    github_spdx TEXT,               -- GitHub's own detection; NULL when it isn't sure
    files       TEXT NOT NULL,      -- JSON {path: text}; {} = no licence file found
    checked_at  TEXT NOT NULL
);
