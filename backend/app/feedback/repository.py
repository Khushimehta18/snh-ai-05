"""Store and read outcomes. Append-only: a correction is a new row and the newest row wins."""
import json
import sqlite3

from backend.app.evidence.repository import _rows
from backend.app.feedback.models import AttributionRecord, NewAttribution, NewOutcome, OutcomeRecord


def insert_outcome(db: sqlite3.Connection, outcome: NewOutcome) -> int:
    """Insert without opening a transaction, so a caller can store it with its audit event atomically."""
    cur = db.execute(
        "INSERT INTO outcome(decision_id, observed, reported_by, source_note, simulated, reported_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            outcome.decision_id, outcome.observed.value, outcome.reported_by.value, outcome.source_note,
            int(outcome.simulated), outcome.reported_at,
        ),
    )
    outcome_id = cur.lastrowid
    assert outcome_id is not None
    return outcome_id


def _record(row: sqlite3.Row) -> OutcomeRecord:
    return OutcomeRecord(
        id=row["id"], decision_id=row["decision_id"], observed=row["observed"], reported_by=row["reported_by"],
        source_note=row["source_note"], simulated=bool(row["simulated"]), reported_at=row["reported_at"],
        created_at=row["created_at"],
    )


def list_outcomes(db: sqlite3.Connection, decision_id: int) -> list[OutcomeRecord]:
    """Every outcome reported for a decision, oldest first; the last one is the current one."""
    return [_record(r) for r in _rows(db, "SELECT * FROM outcome WHERE decision_id = ? ORDER BY id", (decision_id,))]


def pending_decisions(db: sqlite3.Connection) -> list[int]:
    """Decision ids with no outcome yet, oldest first. They are excluded from every outcome metric."""
    rows = _rows(
        db, "SELECT d.id FROM decision d WHERE NOT EXISTS (SELECT 1 FROM outcome o WHERE o.decision_id = d.id) "
        "ORDER BY d.id"
    )
    return [int(r["id"]) for r in rows]


def insert_attribution(db: sqlite3.Connection, a: NewAttribution) -> int:
    """Insert without opening a transaction, so a caller can store it with the outcome and its events atomically."""
    cur = db.execute(
        "INSERT INTO error_attribution(decision_id, outcome_id, primary_cause, secondary_cause, method_version, "
        "evidence) VALUES (?, ?, ?, ?, ?, ?)",
        (
            a.decision_id, a.outcome_id, a.primary_cause.value, a.secondary_cause.value if a.secondary_cause else None,
            a.method_version, json.dumps(a.evidence, sort_keys=True),
        ),
    )
    assert cur.lastrowid is not None
    return cur.lastrowid


def _attribution(row: sqlite3.Row) -> AttributionRecord:
    return AttributionRecord(
        id=row["id"], decision_id=row["decision_id"], outcome_id=row["outcome_id"],
        primary_cause=row["primary_cause"], secondary_cause=row["secondary_cause"],
        method_version=row["method_version"], evidence=json.loads(row["evidence"]), created_at=row["created_at"],
    )


def attribution_for_outcome(db: sqlite3.Connection, outcome_id: int) -> AttributionRecord | None:
    rows = _rows(db, "SELECT * FROM error_attribution WHERE outcome_id = ?", (outcome_id,))
    return _attribution(rows[0]) if rows else None


def list_attributions(db: sqlite3.Connection, decision_id: int) -> list[AttributionRecord]:
    """Every attribution of a decision, oldest first (one per wrong outcome)."""
    rows = _rows(db, "SELECT * FROM error_attribution WHERE decision_id = ? ORDER BY id", (decision_id,))
    return [_attribution(r) for r in rows]
