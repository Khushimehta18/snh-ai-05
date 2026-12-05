"""Store and read calibrator state. Append-only: an update is a new row and the latest row of a bucket is current."""
import json
import sqlite3

from backend.app.confidence.models import CalibrationState, ConfidenceComponents, ConfidenceRecord, NewConfidence
from backend.app.evidence.repository import _rows, _run


def latest_state(db: sqlite3.Connection, bucket: str) -> CalibrationState | None:
    rows = _rows(db, "SELECT * FROM calibration_state WHERE bucket = ? ORDER BY id DESC LIMIT 1", (bucket,))
    if not rows:
        return None
    r = rows[0]
    return CalibrationState(
        bucket=r["bucket"], correct=r["correct"], total=r["total"], calibrator_version=r["calibrator_version"]
    )


def insert_state(db: sqlite3.Connection, state: CalibrationState) -> None:
    """Insert without opening a transaction, so a caller can store it with an outcome and its audit event atomically."""
    db.execute(
        "INSERT INTO calibration_state(bucket, correct, total, calibrator_version) VALUES (?, ?, ?, ?)",
        (state.bucket, state.correct, state.total, state.calibrator_version),
    )


def append_state(db: sqlite3.Connection, state: CalibrationState) -> None:
    _run(db, lambda: insert_state(db, state))


def count_states(db: sqlite3.Connection) -> int:
    """How many calibration updates exist so far, over all buckets (used to number calibrator versions)."""
    return int(db.execute("SELECT COUNT(*) FROM calibration_state").fetchone()[0])


def insert_confidence(db: sqlite3.Connection, c: NewConfidence) -> int:
    """Insert without opening a transaction, so a caller can store it with the decision atomically."""
    cur = db.execute(
        "INSERT INTO confidence_record(decision_id, evidence_confidence, decision_confidence, components, bucket, "
        "formula_version, calibrator_version, prior_alpha, prior_beta, bucket_correct, bucket_total) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            c.decision_id, c.evidence_confidence, c.decision_confidence, c.components.model_dump_json(), c.bucket,
            c.formula_version, c.calibrator_version, c.prior_alpha, c.prior_beta, c.bucket_correct, c.bucket_total,
        ),
    )
    assert cur.lastrowid is not None
    return cur.lastrowid


def get_confidence(db: sqlite3.Connection, decision_id: int) -> ConfidenceRecord | None:
    rows = _rows(db, "SELECT * FROM confidence_record WHERE decision_id = ?", (decision_id,))
    if not rows:
        return None
    r = rows[0]
    return ConfidenceRecord(
        id=r["id"], created_at=r["created_at"], decision_id=r["decision_id"],
        evidence_confidence=r["evidence_confidence"], decision_confidence=r["decision_confidence"],
        components=ConfidenceComponents(**json.loads(r["components"])), bucket=r["bucket"],
        formula_version=r["formula_version"], calibrator_version=r["calibrator_version"],
        prior_alpha=r["prior_alpha"], prior_beta=r["prior_beta"], bucket_correct=r["bucket_correct"],
        bucket_total=r["bucket_total"],
    )
