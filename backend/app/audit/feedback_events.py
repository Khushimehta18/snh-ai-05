"""Audit events for outcomes, attributions and recalibrations (Issue #166, FR12 and FR15 to FR17).

Built from plain values so that this package does not import the feedback package. Payloads hold ids, labels, versions,
counts and hashes. The reporter's note is untrusted text: only its SHA-256 is recorded, never the text. Nothing from a
model is recorded. Appending is done by the caller inside its own transaction (see `record` in stages.py).
"""
import hashlib
from typing import Any

from backend.app.audit.models import NewAuditEvent, Stage


def note_hash(note: str) -> str:
    return hashlib.sha256(note.encode("utf-8")).hexdigest()


def outcome_event(
    application_id: int, decision_id: int, outcome_id: int, observed: str, reported_by: str, simulated: bool,
    note: str, label: str, correct: bool, supersedes: int | None,
) -> NewAuditEvent:
    payload: dict[str, Any] = {
        "outcome_id": outcome_id, "observed": observed, "reported_by": reported_by, "simulated": simulated,
        "note_hash": note_hash(note), "decision_label": label, "correct": correct, "supersedes_outcome_id": supersedes,
    }
    return NewAuditEvent(
        stage=Stage.OUTCOME, payload=payload, application_id=application_id, decision_id=decision_id
    )


def attribution_event(
    application_id: int, decision_id: int, attribution_id: int, outcome_id: int, primary_cause: str,
    secondary_cause: str | None, method_version: str, evidence_hash: str,
) -> NewAuditEvent:
    payload: dict[str, Any] = {
        "attribution_id": attribution_id, "outcome_id": outcome_id, "primary_cause": primary_cause,
        "secondary_cause": secondary_cause, "method_version": method_version, "evidence_hash": evidence_hash,
    }
    return NewAuditEvent(
        stage=Stage.ATTRIBUTION, payload=payload, application_id=application_id, decision_id=decision_id
    )


def recalibration_event(
    application_id: int, decision_id: int, outcome_id: int, bucket: str, before: tuple[int, int],
    after: tuple[int, int], calibrator_version: str,
) -> NewAuditEvent:
    """`before` and `after` are (correct, total) of the bucket."""
    payload: dict[str, Any] = {
        "outcome_id": outcome_id, "bucket": bucket, "before": {"correct": before[0], "total": before[1]},
        "after": {"correct": after[0], "total": after[1]}, "calibrator_version": calibrator_version,
    }
    return NewAuditEvent(
        stage=Stage.RECALIBRATION, payload=payload, application_id=application_id, decision_id=decision_id
    )
