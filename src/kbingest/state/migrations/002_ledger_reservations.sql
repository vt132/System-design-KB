-- Token ledger with reservations (docs/05 §5.6, docs/10 M6-1).
-- A row is written as 'reserved' with the worst-case cost BEFORE a call or batch is sent, and
-- settled to 'spent' with the real usage afterwards. Reserved rows count against the budget, so
-- an in-flight batch or a crashed run can never let spending exceed the monthly limit.
ALTER TABLE ledger ADD COLUMN status TEXT NOT NULL DEFAULT 'spent';  -- reserved | spent | released
ALTER TABLE ledger ADD COLUMN ref TEXT;                               -- batch job name / call id
ALTER TABLE ledger ADD COLUMN thought_tokens INTEGER NOT NULL DEFAULT 0;  -- billed as output
ALTER TABLE ledger ADD COLUMN calls INTEGER NOT NULL DEFAULT 1;
ALTER TABLE ledger ADD COLUMN invalid_outputs INTEGER NOT NULL DEFAULT 0;  -- wasted spend (docs/09)
CREATE INDEX ledger_by_month ON ledger (ts, queue, status);

-- Every LLM output, valid or not, with the prompt version that produced it (docs/10 M6-2).
CREATE TABLE llm_outputs (
    id             INTEGER PRIMARY KEY,
    ts             TEXT NOT NULL,
    queue          TEXT NOT NULL,
    task           TEXT NOT NULL,      -- e.g. triage
    subject        TEXT NOT NULL,      -- e.g. the candidate key
    model          TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    ledger_id      INTEGER REFERENCES ledger(id),
    valid          INTEGER NOT NULL,
    output         TEXT NOT NULL,      -- validated JSON, or the raw text when invalid
    error          TEXT
);
CREATE INDEX llm_outputs_by_subject ON llm_outputs (task, subject);

-- Live price checks (D32): before any LLM spending, the pricing page is fetched and compared with
-- models.yaml. Spending is blocked unless the latest check for the model is ok and recent.
CREATE TABLE price_checks (
    id         INTEGER PRIMARY KEY,
    ts         TEXT NOT NULL,
    model      TEXT NOT NULL,
    ok         INTEGER NOT NULL,      -- 1 only if every live price equals models.yaml
    configured TEXT NOT NULL,         -- JSON prices from models.yaml
    live       TEXT,                  -- JSON prices parsed from the page (NULL if unparsable)
    error      TEXT
);
CREATE INDEX price_checks_by_model ON price_checks (model, ts);
