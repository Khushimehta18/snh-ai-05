"""Run one decision end to end and store everything in one transaction (Issue #125).

Order: assemble the verified evidence, detect findings, decide with the chosen rules version, compute the evidence and
decision confidence, then write findings (and their edges), the decision with its rule results and the confidence
record together with their audit events. A failure leaves none of them. The computation before the write is pure.

Findings are detected with the thresholds of `finding_policy` for every decision, so the confidence reflects conflicts
even when an older rules version, which does not act on findings, is chosen.
"""
import sqlite3
from datetime import date
from pathlib import Path

from backend.app.audit.anchor import refresh_after_commit
from backend.app.audit.stages import decision_events, record
from backend.app.confidence.calibrator import bucket_for, decision_confidence, to_record
from backend.app.confidence.config import CalibratorConfig, ConfidenceConfig
from backend.app.confidence.evidence import evidence_confidence
from backend.app.confidence.repository import insert_confidence, latest_state
from backend.app.decision import repository as decisions
from backend.app.decision.inputs import assemble
from backend.app.decision.models import DecisionRecord
from backend.app.decision.pipeline import decide
from backend.app.decision.prepare import attach_findings
from backend.app.evidence.repository import _run
from backend.app.findings.repository import insert_findings
from backend.app.policy.config import PolicyConfig


def run_decision(
    db: sqlite3.Connection,
    application_id: int,
    policy: PolicyConfig,
    finding_policy: PolicyConfig,
    confidence_cfg: ConfidenceConfig,
    calibrator_cfg: CalibratorConfig,
    as_of: date,
    anchor_path: Path | None = None,
) -> DecisionRecord:
    if not finding_policy.checks_findings or finding_policy.max_document_age_days is None:
        raise ValueError("finding_policy must set income_tolerance and max_document_age_days")
    data = attach_findings(assemble(db, application_id, policy, as_of), policy)  # what the decision acts on
    with_findings = attach_findings(data, finding_policy) if not policy.checks_findings else data
    decision = decide(data, policy)
    evidence = evidence_confidence(
        with_findings, policy.required_documents, finding_policy.max_document_age_days, confidence_cfg
    )
    state = latest_state(db, bucket_for(decision.label.value, evidence.value, calibrator_cfg))
    outcome = decision_confidence(decision.label.value, evidence, state, calibrator_cfg)

    def write() -> int:
        insert_findings(db, list(with_findings.findings))
        decision_id = decisions.insert_decision(db, decision)
        insert_confidence(db, to_record(decision_id, evidence, outcome))
        events = decision_events(decision_id, decision, data, with_findings, policy, finding_policy, evidence, outcome)
        record(db, events)
        return decision_id

    decision_id = _run(db, write)
    refresh_after_commit(db, anchor_path)  # after the commit, never inside the transaction
    stored = [d for d in decisions.list_decisions(db, application_id) if d.id == decision_id]
    return stored[0]
