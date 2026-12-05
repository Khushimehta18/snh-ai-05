-- Audit events (Issue #143). One append-only row per pipeline stage, chained by SHA-256 so that edits, deletions and
-- reordering can be detected (verification is Issue #144; the external head hash that catches removal of the newest
-- events is Issue #145). The chain shows tampering, not that a decision was right.
-- The payload holds structured facts, versions and hashes. It never holds evidence free text or model output text.
CREATE TABLE audit_event (
    id INTEGER PRIMARY KEY,
    sequence INTEGER NOT NULL UNIQUE CHECK (sequence >= 1),
    application_id INTEGER REFERENCES application(id),
    decision_id INTEGER REFERENCES decision(id),
    stage TEXT NOT NULL CHECK (stage IN (
        'evidence_assembled', 'findings', 'rules', 'confidence', 'decision', 'model_call', 'read'
    )),
    payload TEXT NOT NULL CHECK (json_valid(payload) AND json_type(payload) = 'object'),
    payload_hash TEXT NOT NULL CHECK (length(payload_hash) = 64),
    previous_hash TEXT NOT NULL UNIQUE CHECK (length(previous_hash) = 64), -- unique: the chain cannot fork
    record_hash TEXT NOT NULL UNIQUE CHECK (length(record_hash) = 64),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    -- the first event follows the fixed genesis value (64 zeros)
    CHECK (sequence > 1 OR previous_hash = '0000000000000000000000000000000000000000000000000000000000000000')
);

CREATE INDEX audit_event_decision ON audit_event(decision_id, sequence);
CREATE INDEX audit_event_application ON audit_event(application_id, sequence);

-- Same effect as make_append_only in backend/app/db/connection.py (a migration cannot call Python).
CREATE TRIGGER audit_event_no_update BEFORE UPDATE ON audit_event BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER audit_event_no_delete BEFORE DELETE ON audit_event BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
