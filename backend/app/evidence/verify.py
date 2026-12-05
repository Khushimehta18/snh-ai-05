"""Deterministic verification: raw evidence becomes verified or rejected with a reason (Issue #82).

Only these rules decide. They never read the free text, so text cannot influence the result, and they never
compare documents with each other: conflict, staleness and missing-document detection are Phase 6.
"""
import sqlite3
from datetime import date, datetime
from typing import NamedTuple

from backend.app.evidence import repository as repo
from backend.app.evidence.models import EvidenceRecord, Status, StatusEvent

ACTOR = "system:verify-v1"
EARLIEST = date(2000, 1, 1)  # judgment: nothing in this project can be older
INCOME_DOCS = ("payslip", "bank_statement")
KNOWN_DOCS = (*INCOME_DOCS, "id_document")


class VerificationResult(NamedTuple):
    evidence_id: int
    status: Status
    reason: str
    changed: bool  # False when the item had already been decided


def check_evidence(ev: EvidenceRecord) -> list[str]:
    """Return the failed rules; an empty list means the evidence passes."""
    failures = []
    if ev.doc_type not in KNOWN_DOCS:
        failures.append(f"unsupported document type {ev.doc_type!r}")
    if ev.doc_type in INCOME_DOCS:
        income = ev.content.get("income")
        if isinstance(income, bool) or not isinstance(income, int | float) or income <= 0:
            failures.append("required field income is missing or not a positive number")
    try:
        seen = datetime.fromisoformat(ev.source_timestamp).date()
        received = date.fromisoformat(ev.retrieved_at[:10])
        if seen > received:
            failures.append("source timestamp is after the time it was received")
        elif seen < EARLIEST:
            failures.append(f"source timestamp is before {EARLIEST.isoformat()}")
    except ValueError:
        failures.append("source timestamp is not a valid ISO 8601 date")
    if repo.content_hash(ev.content, ev.free_text) != ev.content_hash:
        failures.append("content hash does not match the stored content")
    return failures


def verify_evidence(db: sqlite3.Connection, evidence_id: int) -> VerificationResult:
    ev = repo.get_evidence(db, evidence_id)
    if ev is None:
        raise ValueError(f"evidence {evidence_id} not found")
    if ev.status is not Status.RAW:
        _, reason, _ = repo.status_history(db, evidence_id)[-1]
        return VerificationResult(evidence_id, ev.status, reason, False)
    failures = check_evidence(ev)
    status = Status.REJECTED if failures else Status.VERIFIED
    reason = "; ".join(failures) if failures else "schema, required fields, timestamp and hash checks passed"
    repo.record_status(db, StatusEvent(evidence_id=evidence_id, status=status, reason=reason, actor=ACTOR))
    return VerificationResult(evidence_id, status, reason, True)


def verify_application(db: sqlite3.Connection, application_id: int) -> list[VerificationResult]:
    return [verify_evidence(db, ev.id) for ev in repo.list_evidence(db, application_id)]
