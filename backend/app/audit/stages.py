"""Audit events for the stages of a decision run and for model calls (Issue #146, FR12 and FR18).

Payloads are built here as plain data: ids, content hashes, versions, outcomes and numbers. They never hold evidence
free text, document content, model output text or any private reasoning, and a failed model call records only the
exception type. The decision events are appended in the same transaction as the decision (see decision/run.py).
"""
import sqlite3
from typing import Any

from backend.app.audit.chain import append_event, payload_hash
from backend.app.audit.models import NewAuditEvent, Stage
from backend.app.confidence.calibrator import DecisionConfidence
from backend.app.confidence.evidence import EvidenceConfidence
from backend.app.decision.inputs import DecisionInput
from backend.app.decision.models import NewDecision
from backend.app.policy.config import PolicyConfig


def decision_events(
    decision_id: int,
    decision: NewDecision,
    data: DecisionInput,
    all_findings: DecisionInput,
    policy: PolicyConfig,
    finding_policy: PolicyConfig,
    evidence: EvidenceConfidence,
    confidence: DecisionConfidence,
) -> list[NewAuditEvent]:
    """The five stage events of one decision, in pipeline order."""
    app_id = decision.application_id
    snapshot = decision.snapshot

    def event(stage: Stage, payload: dict[str, Any]) -> NewAuditEvent:
        return NewAuditEvent(stage=stage, payload=payload, application_id=app_id, decision_id=decision_id)

    findings = [
        {"kind": f.kind.value, "severity": f.severity.value, "evidence_ids": sorted(set(f.evidence_ids))}
        for f in all_findings.findings
    ]
    return [
        event(Stage.EVIDENCE_ASSEMBLED, {
            "as_of": snapshot["as_of"], "stated_income": snapshot["stated_income"],
            "requested_amount": snapshot["requested_amount"], "used": snapshot["used"],
            "excluded": snapshot["excluded"], "missing_documents": snapshot["missing_documents"],
            "input_hash": payload_hash(snapshot),
        }),
        event(Stage.FINDINGS, {
            "detector_versions": sorted({f.detector_version for f in all_findings.findings}),
            "income_tolerance": finding_policy.income_tolerance,
            "max_document_age_days": finding_policy.max_document_age_days,
            "acted_on_by_rules": policy.checks_findings, "findings": findings,
        }),
        event(Stage.RULES, {
            "rules_version": decision.rules_version,
            "rule_results": [
                {"rule_id": r.rule_id, "rule_version": r.rule_version, "outcome": r.outcome.value, "inputs": r.inputs}
                for r in decision.rule_results
            ],
        }),
        event(Stage.CONFIDENCE, {
            "formula_version": evidence.formula_version, "calibrator_version": confidence.calibrator_version,
            "evidence_confidence": evidence.value, "decision_confidence": confidence.value,
            "components": evidence.components.model_dump(), "bucket": confidence.bucket,
            "prior_alpha": confidence.prior_alpha, "prior_beta": confidence.prior_beta,
            "bucket_correct": confidence.bucket_correct, "bucket_total": confidence.bucket_total,
        }),
        event(Stage.DECISION, {
            "label": decision.label.value, "reason_code": decision.reason_code, "rules_version": decision.rules_version,
            "as_of": decision.as_of.isoformat(),
        }),
    ]


def record(db: sqlite3.Connection, events: list[NewAuditEvent]) -> None:
    """Append in order inside the caller's transaction."""
    for event in events:
        append_event(db, event)
