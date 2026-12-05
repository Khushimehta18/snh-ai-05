-- Evidence data model (Issue #77). Rows are never updated: a status change is a new
-- evidence_status_event row, and a corrected source reliability is a new source row.
CREATE TABLE application (
    id INTEGER PRIMARY KEY,
    external_ref TEXT,
    stated_income REAL NOT NULL CHECK (stated_income > 0),
    requested_amount REAL NOT NULL CHECK (requested_amount > 0),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE source (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    source_type TEXT NOT NULL,
    reliability REAL NOT NULL CHECK (reliability BETWEEN 0 AND 1),
    reliability_basis TEXT NOT NULL CHECK (length(reliability_basis) > 0),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE evidence (
    id INTEGER PRIMARY KEY,
    application_id INTEGER NOT NULL REFERENCES application(id),
    source_id INTEGER NOT NULL REFERENCES source(id),
    doc_type TEXT NOT NULL,
    content TEXT NOT NULL CHECK (json_valid(content)),
    free_text TEXT NOT NULL DEFAULT '',
    content_hash TEXT NOT NULL CHECK (length(content_hash) = 64),
    source_timestamp TEXT NOT NULL,
    retrieved_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    injection_flag INTEGER NOT NULL DEFAULT 0 CHECK (injection_flag IN (0, 1)),
    UNIQUE (application_id, content_hash)
);

CREATE TABLE evidence_status_event (
    id INTEGER PRIMARY KEY,
    evidence_id INTEGER NOT NULL REFERENCES evidence(id),
    status TEXT NOT NULL CHECK (status IN ('raw', 'verified', 'rejected')),
    reason TEXT NOT NULL,
    actor TEXT NOT NULL,
    at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

-- Model output is kept apart from evidence: it is an interpretation, never verified evidence.
CREATE TABLE interpretation (
    id INTEGER PRIMARY KEY,
    evidence_id INTEGER NOT NULL REFERENCES evidence(id),
    fields TEXT NOT NULL CHECK (json_valid(fields)),
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    fell_back INTEGER NOT NULL DEFAULT 0 CHECK (fell_back IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE edge (
    id INTEGER PRIMARY KEY,
    application_id INTEGER NOT NULL REFERENCES application(id),
    from_evidence_id INTEGER NOT NULL REFERENCES evidence(id),
    to_evidence_id INTEGER NOT NULL REFERENCES evidence(id),
    relation TEXT NOT NULL CHECK (relation IN ('supports', 'contradicts', 'duplicates', 'derived_from')),
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    CHECK (from_evidence_id <> to_evidence_id),
    UNIQUE (from_evidence_id, to_evidence_id, relation)
);

-- Both ends of an edge must belong to the edge's application.
CREATE TRIGGER edge_same_application BEFORE INSERT ON edge
WHEN (SELECT COUNT(*) FROM evidence
      WHERE id IN (NEW.from_evidence_id, NEW.to_evidence_id) AND application_id = NEW.application_id) <> 2
BEGIN SELECT RAISE(ABORT, 'edge ends must belong to the edge application'); END;

CREATE INDEX evidence_application ON evidence(application_id);
CREATE INDEX status_event_evidence ON evidence_status_event(evidence_id, id);
CREATE INDEX edge_application ON edge(application_id);

-- Append-only, same triggers as make_append_only in backend/app/db/connection.py
-- (a migration cannot call Python, so a test checks both produce the same behaviour).
CREATE TRIGGER source_no_update BEFORE UPDATE ON source BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER source_no_delete BEFORE DELETE ON source BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER evidence_no_update BEFORE UPDATE ON evidence BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER evidence_no_delete BEFORE DELETE ON evidence BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER evidence_status_event_no_update BEFORE UPDATE ON evidence_status_event BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER evidence_status_event_no_delete BEFORE DELETE ON evidence_status_event BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER interpretation_no_update BEFORE UPDATE ON interpretation BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER interpretation_no_delete BEFORE DELETE ON interpretation BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER edge_no_update BEFORE UPDATE ON edge BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
CREATE TRIGGER edge_no_delete BEFORE DELETE ON edge BEGIN SELECT RAISE(ABORT, 'append-only table'); END;
