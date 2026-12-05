"""Store and read calibrator state. Append-only: an update is a new row and the latest row of a bucket is current."""
import sqlite3

from backend.app.confidence.models import CalibrationState
from backend.app.evidence.repository import _rows, _run


def latest_state(db: sqlite3.Connection, bucket: str) -> CalibrationState | None:
    rows = _rows(db, "SELECT * FROM calibration_state WHERE bucket = ? ORDER BY id DESC LIMIT 1", (bucket,))
    if not rows:
        return None
    r = rows[0]
    return CalibrationState(
        bucket=r["bucket"], correct=r["correct"], total=r["total"], calibrator_version=r["calibrator_version"]
    )


def append_state(db: sqlite3.Connection, state: CalibrationState) -> None:
    _run(
        db,
        lambda: db.execute(
            "INSERT INTO calibration_state(bucket, correct, total, calibrator_version) VALUES (?, ?, ?, ?)",
            (state.bucket, state.correct, state.total, state.calibrator_version),
        ),
    )
