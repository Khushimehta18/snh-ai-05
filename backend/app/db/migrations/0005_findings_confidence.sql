-- Findings, confidence records and calibrator state (Issue #119). All three are append-only.
-- A finding is something a deterministic check noticed about an application's evidence. Detecting it again with the
-- same detector version and as-of date adds nothing (the UNIQUE key), so reruns are idempotent.
CREATE TABLE finding (
    id INTEGER PRIMARY KEY,
    application_id INTEGER NOT NULL REFERENCES application(id),
    kind TEXT NOT NULL CHECK (kind IN ('income_mismatch', 'employer_mismatch', 'temporal', 'stale', 'duplicate')),
    severity TEXT NOT NULL CHECK (severity IN ('high', 'low')),
    evidence_ids TEXT NOT NULL CHECK (json_valid(evidence_ids) AND json_array_length(evidence_ids) > 0),
    evidence_key TEXT NOT NULL CHECK (length(evidence_key) > 0), -- the sorted ids joined with commas
    details TEXT NOT NULL CHECK (json_valid(details)),
    detector_version TEXT NOT NULL CHECK (length(detector_version) > 0),
    as_of TEXT NOT NULL CHECK (length(as_of) = 10),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    UNIQUE (application_id, kind, evidence_key, detector_version, as_of)
);

-- The confidence of one decision. Evidence confidence, decision confidence and the components are separate columns:
-- one blended number would hide which part is weak. The prior and the bucket counts used are stored so the value can
-- be recomputed.
CREATE TABLE confidence_record (
    id INTEGER PRIMARY KEY,
    decision_id INTEGER NOT NULL UNIQUE REFERENCES decision(id),
    evidence_confidence REAL NOT NULL CHECK (evidence_confidence >= 0 AND evidence_confidence <= 1),
    decision_confidence REAL NOT NULL CHECK (decision_confidence >= 0 AND decision_confidence <= 1),
    components TEXT NOT NULL CHECK (json_valid(components)),
    bucket TEXT NOT NULL CHECK (length(bucket) > 0),
    formula_version TEXT NOT NULL CHECK (length(formula_version) > 0),
    calibrator_version TEXT NOT NULL CHECK (length(calibrator_version) > 0),
    prior_alpha REAL NOT NULL CHECK (prior_alpha > 0),
    prior_beta REAL NOT NULL CHECK (prior_beta > 0),
    bucket_correct INTEGER NOT NULL CHECK (bucket_correct >= 0),
    bucket_total INTEGER NOT NULL CHECK (bucket_total >= bucket_correct),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

-- Outcome counts per bucket. An update is a new row; the latest row of a bucket is current.
CREATE TABLE calibration_state (
    id INTEGER PRIMARY KEY,
    bucket TEXT NOT NULL CHECK (length(bucket) > 0),
    correct INTEGER NOT NULL CHECK (correct >= 0),
    total INTEGER NOT NULL CHECK (total >= correct),
    calibrator_version TEXT NOT NULL CHECK (length(calibrator_version) > 0),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE INDEX finding_application ON finding(application_id, id);
CREATE INDEX calibration_state_bucket ON calibration_state(bucket, id);

-- Same effect as make_append_only in backend/app/db/connection.py (a migration cannot call Python).
CREATE TRIGGER finding_no_update BEFORE UPDATE ON finding BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER finding_no_delete BEFORE DELETE ON finding BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER confidence_record_no_update BEFORE UPDATE ON confidence_record
BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER confidence_record_no_delete BEFORE DELETE ON confidence_record
BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER calibration_state_no_update BEFORE UPDATE ON calibration_state
BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER calibration_state_no_delete BEFORE DELETE ON calibration_state
BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
