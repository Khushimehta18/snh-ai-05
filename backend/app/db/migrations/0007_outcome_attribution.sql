-- Outcomes and error attributions (Issue #165). Both are append-only: an outcome that arrives later is a new row, and a
-- correction is another new row for the same decision (the newest row wins; earlier rows stay).
-- Every outcome in this project is synthetic. `simulated` says so and keeps these rows apart from any real record.
-- The note is short free text typed by a reporter. It is untrusted data: no rule and no model reads it.
CREATE TABLE outcome (
    id INTEGER PRIMARY KEY,
    decision_id INTEGER NOT NULL REFERENCES decision(id),
    observed TEXT NOT NULL CHECK (observed IN ('repaid', 'defaulted', 'reviewer_approve', 'reviewer_reject')),
    reported_by TEXT NOT NULL CHECK (reported_by IN ('human', 'code', 'simulated')),
    source_note TEXT NOT NULL DEFAULT '' CHECK (length(source_note) <= 200),
    simulated INTEGER NOT NULL CHECK (simulated IN (0, 1)),
    reported_at TEXT NOT NULL CHECK (length(reported_at) > 0),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    CHECK (reported_by <> 'simulated' OR simulated = 1)
);
CREATE INDEX outcome_decision ON outcome(decision_id, id);

-- Why a wrong decision was wrong: a primary cause and an optional, different secondary cause (FR16, FR17).
CREATE TABLE error_attribution (
    id INTEGER PRIMARY KEY,
    decision_id INTEGER NOT NULL REFERENCES decision(id),
    outcome_id INTEGER NOT NULL REFERENCES outcome(id),
    primary_cause TEXT NOT NULL CHECK (primary_cause IN (
        'evidence_missing', 'evidence_wrong_or_stale', 'conflict_undetected', 'policy_rule_error',
        'model_judgment', 'calibration_error', 'outcome_unreliable'
    )),
    secondary_cause TEXT CHECK (secondary_cause IS NULL OR secondary_cause IN (
        'evidence_missing', 'evidence_wrong_or_stale', 'conflict_undetected', 'policy_rule_error',
        'model_judgment', 'calibration_error', 'outcome_unreliable'
    )),
    method_version TEXT NOT NULL CHECK (length(method_version) > 0),
    evidence TEXT NOT NULL CHECK (json_valid(evidence) AND json_type(evidence) = 'object'),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    CHECK (secondary_cause IS NULL OR secondary_cause <> primary_cause),
    UNIQUE (outcome_id)
);
CREATE INDEX error_attribution_decision ON error_attribution(decision_id, id);

-- Same effect as make_append_only in backend/app/db/connection.py (a migration cannot call Python).
CREATE TRIGGER outcome_no_update BEFORE UPDATE ON outcome BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER outcome_no_delete BEFORE DELETE ON outcome BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER error_attribution_no_update BEFORE UPDATE ON error_attribution BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER error_attribution_no_delete BEFORE DELETE ON error_attribution BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
