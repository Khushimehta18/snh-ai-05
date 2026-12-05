"""Ingest an outcome for a decision (Issue #167, FR15).

Whether the decision was right is a pure function of the decision label, the observed result and the versioned outcome
rules. The note a reporter types is untrusted text: it is stored and its hash is audited, and nothing here reads it.
The outcome and its audit event are written in one transaction; the anchor is refreshed after the commit.
The same transaction recalibrates the decision's bucket (recalibrate.py, Issue #168) and, when the decision was
wrong, stores its attribution (attribute.py, Issues #169 and #170), each with its audit event.
"""
import logging
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from backend.app.audit.anchor import refresh_after_commit
from backend.app.audit.chain import payload_hash
from backend.app.audit.feedback_events import attribution_event, outcome_event, recalibration_event
from backend.app.audit.stages import record
from backend.app.confidence.config import CalibratorConfig
from backend.app.decision import repository as decisions
from backend.app.errors import AppError
from backend.app.evidence.repository import _run
from backend.app.feedback import repository as repo
from backend.app.feedback.attribute import Corrections, attribute
from backend.app.feedback.config import OutcomeRules
from backend.app.feedback.models import AttributionRecord, NewOutcome, Observed, OutcomeRecord
from backend.app.feedback.recalibrate import Recalibration, recalibrate
from backend.app.policy.config import PolicyConfig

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
    recalibration: Recalibration | None  # None for a decision made before confidence records existed
    attribution: AttributionRecord | None  # None when the decision was right


def ingest_outcome(
    db: sqlite3.Connection, new: NewOutcome, rules: OutcomeRules, calibrator: CalibratorConfig,
    policies: dict[str, PolicyConfig], finding_policy: PolicyConfig, corrections: Corrections | None = None,
    anchor_path: Path | None = None,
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
    previous_correct = correctness(label, previous[-1].observed, rules) if previous else None
    policy = policies.get(decision.rules_version)
    if policy is None:
        raise AppError("rules_version_unknown", f"rules version {decision.rules_version!r} is not loaded", 422)
    changes: list[Recalibration] = []

    def write() -> int:
        outcome_id = repo.insert_outcome(db, new)
        record(db, [outcome_event(
            decision.application_id, decision.id, outcome_id, new.observed.value, new.reported_by.value,
            new.simulated, new.source_note, label, correct, supersedes,
        )])
        change = recalibrate(db, decision.id, previous_correct, correct, calibrator)
        if change is not None:
            changes.append(change)
            if change.changed:
                record(db, [recalibration_event(
                    decision.application_id, decision.id, outcome_id, change.bucket,
                    (change.before_correct, change.before_total), (change.after_correct, change.after_total),
                    change.calibrator_version,
                )])
        pending = attribute(
            db, decision, outcome_id, new.observed, correct, corrections, policy, finding_policy, calibrator
        )
        if pending is not None:
            attribution_id = repo.insert_attribution(db, pending)
            record(db, [attribution_event(
                decision.application_id, decision.id, attribution_id, outcome_id, pending.primary_cause.value,
                pending.secondary_cause.value if pending.secondary_cause else None, pending.method_version,
                payload_hash(pending.evidence),
            )])
        return outcome_id

    outcome_id = _run(db, write)
    refresh_after_commit(db, anchor_path)
    stored = repo.list_outcomes(db, new.decision_id)[-1]
    assert stored.id == outcome_id
    return IngestResult(
        outcome=stored, decision_label=label, correct=correct, supersedes_outcome_id=supersedes,
        recalibration=changes[0] if changes else None, attribution=repo.attribution_for_outcome(db, outcome_id),
    )


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

