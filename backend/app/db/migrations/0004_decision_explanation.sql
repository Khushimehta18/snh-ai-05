-- Model-drafted explanations of decisions (Issue #104). Kept apart from the decision: nothing reads this table
-- when deciding. A failed attempt is stored as an error so it is visible. Append-only.
CREATE TABLE decision_explanation (
    id INTEGER PRIMARY KEY,
    decision_id INTEGER NOT NULL REFERENCES decision(id),
    summary TEXT,
    error TEXT,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    fell_back INTEGER NOT NULL DEFAULT 0 CHECK (fell_back IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    CHECK ((summary IS NOT NULL AND length(summary) > 0 AND error IS NULL) OR (summary IS NULL AND error IS NOT NULL))
);

CREATE INDEX decision_explanation_decision ON decision_explanation(decision_id, id);

CREATE TRIGGER decision_explanation_no_update BEFORE UPDATE ON decision_explanation
BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER decision_explanation_no_delete BEFORE DELETE ON decision_explanation
BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
