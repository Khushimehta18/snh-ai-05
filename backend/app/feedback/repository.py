"""Store and read outcomes. Append-only: a correction is a new row and the newest row wins."""
import sqlite3

from backend.app.evidence.repository import _rows
from backend.app.feedback.models import NewOutcome, OutcomeRecord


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
