"""Build the input of a decision from stored evidence (Issue #101).

Only verified evidence counts. Rejected and raw evidence is listed as excluded, never silently dropped. The input holds
structured fields and hashes only: free text and model interpretations are not read here.
"""
import sqlite3
from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict

from backend.app.evidence import repository as repo
from backend.app.evidence.models import Status
from backend.app.findings.models import FindingKind, NewFinding, Severity
from backend.app.policy.config import PolicyConfig
from backend.app.policy.rules import RuleInput


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class UsedEvidence(_Frozen):
    evidence_id: int
    doc_type: str
    content_hash: str
    content: dict[str, Any]
    source_timestamp: str  # when the source made the document; detectors compare it with the as-of date
    reliability: float  # source reliability from the proposal table, used by evidence confidence


class ExcludedEvidence(_Frozen):
    evidence_id: int
    doc_type: str
    content_hash: str
    status: Status


class DecisionInput(_Frozen):
    application_id: int
    stated_income: float
    requested_amount: float
    as_of: date
    used: tuple[UsedEvidence, ...]
    excluded: tuple[ExcludedEvidence, ...]
    missing_documents: tuple[str, ...]
    findings: tuple[NewFinding, ...] = ()  # filled by prepare_input when the config asks for findings

    def rule_input(self) -> RuleInput:
        type_of = {e.evidence_id: e.doc_type for e in self.used}
        stale = {
            type_of[i] for f in self.findings if f.kind is FindingKind.STALE for i in f.evidence_ids if i in type_of
        }
        return RuleInput(
            stated_income=self.stated_income,
            requested_amount=self.requested_amount,
            missing_documents=self.missing_documents,
            high_conflicts=tuple(sorted({f.kind.value for f in self.findings if f.severity is Severity.HIGH})),
            stale_documents=tuple(sorted(stale)),
        )

    def snapshot(self) -> dict[str, Any]:
        """What a later replay needs: the as-of date and exactly which evidence was used, excluded or missing."""
        return {
            "as_of": self.as_of.isoformat(),
            "stated_income": self.stated_income,
            "requested_amount": self.requested_amount,
            "used": [e.model_dump(include={"evidence_id", "doc_type", "content_hash"}) for e in self.used],
            "excluded": [e.model_dump(mode="json") for e in self.excluded],
            "missing_documents": list(self.missing_documents),
            "findings": [
                {"kind": f.kind.value, "severity": f.severity.value, "evidence_ids": sorted(set(f.evidence_ids))}
                for f in self.findings
            ],
        }


def assemble(db: sqlite3.Connection, application_id: int, config: PolicyConfig, as_of: date) -> DecisionInput:
    application = repo.get_application(db, application_id)
    if application is None:
        raise LookupError(f"application {application_id} not found")
    used: list[UsedEvidence] = []
    excluded: list[ExcludedEvidence] = []
    for ev in repo.list_evidence(db, application_id):
        ident = {"evidence_id": ev.id, "doc_type": ev.doc_type, "content_hash": ev.content_hash}
        if ev.status is Status.VERIFIED:
            used.append(
                UsedEvidence(
                    **ident, content=ev.content, source_timestamp=ev.source_timestamp, reliability=ev.reliability
                )
            )
        else:
            excluded.append(ExcludedEvidence(**ident, status=ev.status))
    have = {e.doc_type for e in used}
    return DecisionInput(
        application_id=application_id,
        stated_income=application.stated_income,
        requested_amount=application.requested_amount,
        as_of=as_of,
        used=tuple(used),
        excluded=tuple(excluded),
        missing_documents=tuple(d for d in config.required_documents if d not in have),
    )
