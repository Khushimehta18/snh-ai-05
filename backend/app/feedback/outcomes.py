"""Ingest an outcome for a decision (Issue #167, FR15).

Whether the decision was right is a pure function of the decision label, the observed result and the versioned outcome
rules. The note a reporter types is untrusted text: it is stored and its hash is audited, and nothing here reads it.
The outcome and its audit event are written in one transaction; the anchor is refreshed after the commit.
Recalibration and attribution are added by later Issues (#168 to #170) on top of this function.
"""
import logging
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from backend.app.audit.anchor import refresh_after_commit
from backend.app.audit.feedback_events import outcome_event
from backend.app.audit.stages import record
from backend.app.decision import repository as decisions
from backend.app.errors import AppError
from backend.app.evidence.repository import _run
from backend.app.feedback import repository as repo
from backend.app.feedback.config import OutcomeRules
from backend.app.feedback.models import NewOutcome, Observed, OutcomeRecord

log = logging.getLogger(__name__)


def correctness(label: str, observed: Observed | str, rules: OutcomeRules) -> bool:
    """Was the decision right? Pure. Raises ValueError for a result the label cannot have."""
    value = Observed(observed).value
    if value not in rules.allowed[label]:
        raise ValueError(f"{value!r} cannot be reported for a {label} decision")
    return value in rules.correct[label]


class IngestResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    outcome: OutcomeRecord
    decision_label: str
    correct: bool
    supersedes_outcome_id: int | None


def ingest_outcome(
    db: sqlite3.Connection, new: NewOutcome, rules: OutcomeRules, anchor_path: Path | None = None
) -> IngestResult:
    decision = decisions.get_decision(db, new.decision_id)
    if decision is None:
        raise AppError("not_found", f"decision {new.decision_id} not found", 404)
    label = decision.label.value
    try:
        correct = correctness(label, new.observed, rules)
    except ValueError as exc:
        raise AppError("impossible_outcome", str(exc), 409) from exc
    if label in rules.counterfactual_labels and not new.simulated:
        raise AppError(
            "counterfactual_outcome", f"a {label} outcome cannot be observed for real; report it as simulated", 409
        )
    previous = repo.list_outcomes(db, new.decision_id)
    supersedes = previous[-1].id if previous else None

    def write() -> int:
        outcome_id = repo.insert_outcome(db, new)
        record(db, [outcome_event(
            decision.application_id, decision.id, outcome_id, new.observed.value, new.reported_by.value,
            new.simulated, new.source_note, label, correct, supersedes,
        )])
        return outcome_id

    outcome_id = _run(db, write)
    refresh_after_commit(db, anchor_path)
    stored = repo.list_outcomes(db, new.decision_id)[-1]
    assert stored.id == outcome_id
    return IngestResult(outcome=stored, decision_label=label, correct=correct, supersedes_outcome_id=supersedes)


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

