"""Recalibrate the confidence mapping from outcomes (Issue #168, FR10).

Each decision contributes at most one observation to its bucket: the correctness of its newest outcome. A first
outcome adds one observation. A correction that changes the verdict moves one count from correct to wrong or back, and
one that does not change it adds nothing, so a decision is never counted twice. Every change stores a new
calibration_state row with a new calibrator version (the configured version plus the number of updates so far).

Only this counting table changes. No rule threshold and no model changes by itself (project rule), and nothing here
reads outcome text. Which counts may be used to report quality (held out from fitting) is decided in the metrics.
"""
import sqlite3

from pydantic import BaseModel, ConfigDict

from backend.app.confidence.config import CalibratorConfig
from backend.app.confidence.models import CalibrationState
from backend.app.confidence.repository import count_states, get_confidence, insert_state, latest_state


class Recalibration(BaseModel):
    model_config = ConfigDict(frozen=True)

    bucket: str
    before_correct: int
    before_total: int
    after_correct: int
    after_total: int
    calibrator_version: str
    changed: bool


def apply_outcome(
    state: CalibrationState, previous_correct: bool | None, correct: bool, version: str
) -> CalibrationState:
    """The bucket state after this decision's newest verdict. Pure."""
    if previous_correct is None:
        return CalibrationState(
            bucket=state.bucket, correct=state.correct + int(correct), total=state.total + 1, calibrator_version=version
        )
    return CalibrationState(
        bucket=state.bucket, correct=state.correct + int(correct) - int(previous_correct), total=state.total,
        calibrator_version=version,
    )


def recalibrate(
    db: sqlite3.Connection, decision_id: int, previous_correct: bool | None, correct: bool, cfg: CalibratorConfig
) -> Recalibration | None:
    """Update the decision's bucket inside the caller's transaction. None for a decision with no confidence record
    (made before Phase 6), which has no bucket."""
    record = get_confidence(db, decision_id)
    if record is None:
        return None
    current = latest_state(db, record.bucket) or CalibrationState(
        bucket=record.bucket, correct=0, total=0, calibrator_version=cfg.version
    )
    if previous_correct == correct:  # a repeat report of the same verdict
        return Recalibration(
            bucket=record.bucket, before_correct=current.correct, before_total=current.total,
            after_correct=current.correct, after_total=current.total, calibrator_version=current.calibrator_version,
            changed=False,
        )
    version = f"{cfg.version}+r{count_states(db) + 1}"
    new = apply_outcome(current, previous_correct, correct, version)
    insert_state(db, new)
    return Recalibration(
        bucket=record.bucket, before_correct=current.correct, before_total=current.total, after_correct=new.correct,
        after_total=new.total, calibrator_version=version, changed=True,
    )
