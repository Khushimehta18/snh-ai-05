"""Read the audit trail (Issue #148, FR13): one decision's trace, a JSON export, and the chain check.

The chain shows tampering, not that a decision was right. The export prints the head sequence and hash so a reader can
compare it with the anchor file or with an earlier copy.
"""
import sqlite3
from pathlib import Path

from fastapi import APIRouter, Request
from pydantic import BaseModel

from backend.app.audit.anchor import AnchorResult, verify_with_anchor
from backend.app.audit.chain import ChainResult, head, list_events, verify_chain
from backend.app.audit.models import AuditEvent
from backend.app.confidence.models import ConfidenceRecord
from backend.app.confidence.repository import get_confidence
from backend.app.db.connection import session
from backend.app.decision import repository as decisions
from backend.app.decision.models import DecisionRecord
from backend.app.errors import AppError
from backend.app.findings.models import FindingRecord
from backend.app.findings.repository import list_findings

router = APIRouter(tags=["audit"])
EXPORT_VERSION = "audit-export-v1"


class AuditTrail(BaseModel):
    decision_id: int
    application_id: int
    events: list[AuditEvent]


class Head(BaseModel):
    sequence: int
    head_hash: str


class AuditExport(BaseModel):
    schema_version: str
    head: Head  # the newest event of the whole chain at export time
    chain: ChainResult
    decision: DecisionRecord
    confidence: ConfidenceRecord | None
    findings: list[FindingRecord]  # the application's findings for the decision's as-of date
    events: list[AuditEvent]  # this decision's events, in chain order


class VerifyResult(BaseModel):
    ok: bool
    chain: ChainResult
    anchor: AnchorResult


def _db_path(request: Request) -> str:
    path: str = request.app.state.settings.database_path
    return path


def _anchor_path(request: Request) -> Path | None:
    path: Path | None = request.app.state.anchor_path
    return path


def _decision(db: sqlite3.Connection, decision_id: int) -> DecisionRecord:
    found = decisions.get_decision(db, decision_id)
    if found is None:
        raise AppError("not_found", f"decision {decision_id} not found", 404)
    return found


@router.get("/decisions/{decision_id}/audit")
def read_trace(decision_id: int, request: Request) -> AuditTrail:
    with session(_db_path(request)) as db:
        decision = _decision(db, decision_id)
        return AuditTrail(
            decision_id=decision_id, application_id=decision.application_id,
            events=list_events(db, decision_id=decision_id),
        )


@router.get("/decisions/{decision_id}/audit/export")
def export_trace(decision_id: int, request: Request) -> AuditExport:
    with session(_db_path(request)) as db:
        decision = _decision(db, decision_id)
        sequence, head_hash = head(db)
        return AuditExport(
            schema_version=EXPORT_VERSION, head=Head(sequence=sequence, head_hash=head_hash), chain=verify_chain(db),
            decision=decision, confidence=get_confidence(db, decision_id),
            findings=list_findings(db, decision.application_id, decision.as_of),
            events=list_events(db, decision_id=decision_id),
        )


@router.get("/audit/verify")
def verify(request: Request) -> VerifyResult:
    with session(_db_path(request)) as db:
        chain = verify_chain(db)
        anchor = verify_with_anchor(db, _anchor_path(request))
    return VerifyResult(ok=chain.ok and anchor.ok, chain=chain, anchor=anchor)
