-- Decision data model (Issue #99). Decisions and their rule results are never updated or deleted:
-- running the pipeline again adds a new decision row, so the history is kept.
CREATE TABLE decision (
    id INTEGER PRIMARY KEY,
    application_id INTEGER NOT NULL REFERENCES application(id),
    label TEXT NOT NULL CHECK (label IN ('APPROVE', 'REJECT', 'REFER')),
    reason_code TEXT NOT NULL CHECK (length(reason_code) > 0),
    reason TEXT NOT NULL CHECK (length(reason) > 0),
    rules_version TEXT NOT NULL CHECK (length(rules_version) > 0),
    as_of TEXT NOT NULL CHECK (length(as_of) = 10),
    -- evidence ids and content hashes the decision used, plus what was excluded, so a later phase can replay it
    snapshot TEXT NOT NULL CHECK (json_valid(snapshot)),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE rule_result (
    id INTEGER PRIMARY KEY,
    decision_id INTEGER NOT NULL REFERENCES decision(id),
    rule_id TEXT NOT NULL CHECK (length(rule_id) > 0),
    rule_version TEXT NOT NULL CHECK (length(rule_version) > 0),
    outcome TEXT NOT NULL CHECK (outcome IN ('pass', 'fail', 'not_applicable')),
    inputs TEXT NOT NULL CHECK (json_valid(inputs)),
    explanation TEXT NOT NULL,
    UNIQUE (decision_id, rule_id)
);

CREATE INDEX decision_application ON decision(application_id, id);
CREATE INDEX rule_result_decision ON rule_result(decision_id);

-- Same effect as make_append_only in backend/app/db/connection.py (a migration cannot call Python).
CREATE TRIGGER decision_no_update BEFORE UPDATE ON decision BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER decision_no_delete BEFORE DELETE ON decision BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER rule_result_no_update BEFORE UPDATE ON rule_result BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER rule_result_no_delete BEFORE DELETE ON rule_result BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
