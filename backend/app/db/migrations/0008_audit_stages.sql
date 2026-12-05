-- Audit stages for outcomes, attributions and recalibrations (Issue #166).
-- SQLite cannot change a CHECK, so the table is rebuilt: same columns, same values, new stage list. Every row is copied
-- as it is (ids, sequences and all three hashes), and none of the hashes depend on the table, so the chain verifies
-- the same before and after. Nothing references audit_event. The copy runs before the old table's triggers are dropped
-- with it, and the new table gets its indexes and append-only triggers back at the end.
CREATE TABLE audit_event_new (
    id INTEGER PRIMARY KEY,
    sequence INTEGER NOT NULL UNIQUE CHECK (sequence >= 1),
    application_id INTEGER REFERENCES application(id),
    decision_id INTEGER REFERENCES decision(id),
    stage TEXT NOT NULL CHECK (stage IN (
        'evidence_assembled', 'findings', 'rules', 'confidence', 'decision', 'model_call', 'read',
        'outcome', 'attribution', 'recalibration'
    )),
    payload TEXT NOT NULL CHECK (json_valid(payload) AND json_type(payload) = 'object'),
    payload_hash TEXT NOT NULL CHECK (length(payload_hash) = 64),
    previous_hash TEXT NOT NULL UNIQUE CHECK (length(previous_hash) = 64),
    record_hash TEXT NOT NULL UNIQUE CHECK (length(record_hash) = 64),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    CHECK (sequence > 1 OR previous_hash = '0000000000000000000000000000000000000000000000000000000000000000')
);

INSERT INTO audit_event_new(
    id, sequence, application_id, decision_id, stage, payload, payload_hash, previous_hash, record_hash, created_at
) SELECT
    id, sequence, application_id, decision_id, stage, payload, payload_hash, previous_hash, record_hash, created_at
FROM audit_event ORDER BY id;

DROP TABLE audit_event;
ALTER TABLE audit_event_new RENAME TO audit_event;

CREATE INDEX audit_event_decision ON audit_event(decision_id, sequence);
CREATE INDEX audit_event_application ON audit_event(application_id, sequence);
CREATE TRIGGER audit_event_no_update BEFORE UPDATE ON audit_event BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER audit_event_no_delete BEFORE DELETE ON audit_event BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
