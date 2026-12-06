"""Error attribution by replaying the deterministic stages with corrected inputs (Issue #169, FR16 and FR17).

For a decision whose newest outcome says it was wrong, the stored evidence is reassembled under the recorded as-of date
and rules version and the pure `decide` is rerun with ONE correction at a time. A correction that moves the decision
into a label the outcome would have called right is a cause. Causes are tried in a fixed order, so the result is
deterministic:

    evidence_missing          documents that existed but were missing or unverified are supplied
    evidence_wrong_or_stale   stored incomes, dates or the stated income are replaced by the true ones
    conflict_undetected       conflict detection is rerun at half the income tolerance
    policy_rule_error         nothing in the inputs explains it, so the rules gave the wrong verdict on right facts
    outcome_unreliable        the outcome itself is flagged as doubtful (manual flag)

`calibration_error` (the decision was wrong with a confidence at or above the high band) and `model_judgment` (a stored
model interpretation of a used document disagrees with its stored income) can only be secondary causes: the decision
never reads a model (FR6) and a wrong decision is a wrong label, so neither can be the first reason a label changes.
The true facts come from an explicit `Corrections` object (simulated ground truth), never from model text or from the
outcome note. With no corrections the stored facts are taken as true. All outcomes are synthetic.
"""
import sqlite3
from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from backend.app.audit.chain import payload_hash
from backend.app.confidence.config import CalibratorConfig
from backend.app.confidence.repository import get_confidence
from backend.app.decision.inputs import DecisionInput, UsedEvidence, assemble
from backend.app.decision.models import DecisionRecord
from backend.app.decision.pipeline import decide
from backend.app.decision.prepare import attach_findings
from backend.app.evidence import repository as repo
from backend.app.feedback.models import Cause, NewAttribution, Observed
from backend.app.findings.detect import detect_all, relative_difference
from backend.app.policy.config import PolicyConfig

METHOD_VERSION = "attribution-v1"
ORDER = (Cause.EVIDENCE_MISSING, Cause.EVIDENCE_WRONG_OR_STALE, Cause.CONFLICT_UNDETECTED)
ACCEPTABLE = {  # decision label, observed result -> labels the outcome would have called right
    ("APPROVE", "defaulted"): ("REJECT", "REFER"),
    ("REJECT", "repaid"): ("APPROVE",),
    ("REFER", "reviewer_approve"): ("APPROVE",),
}


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class TrueDocument(_Frozen):
    doc_type: str
    income: float | None = None
    source_timestamp: str | None = None  # ISO date of the real document


class Corrections(_Frozen):
    """What was really true (simulated ground truth). Every field is optional."""

    true_income: float | None = Field(default=None, gt=0)
    true_documents: tuple[TrueDocument, ...] = ()  # real documents, including ones missing from the evidence
    outcome_unreliable: bool = False  # manual flag: the outcome label itself is doubtful


def acceptable_labels(label: str, observed: Observed | str) -> tuple[str, ...]:
    return ACCEPTABLE.get((label, Observed(observed).value), ())


def _supply_missing(data: DecisionInput, truth: dict[str, TrueDocument]) -> DecisionInput | None:
    types = [t for t in data.missing_documents if t in truth]
    if not types:
        return None
    added = tuple(
        UsedEvidence(
            evidence_id=-(i + 1), doc_type=t, content_hash="corrected",
            content={} if truth[t].income is None else {"income": truth[t].income},
            source_timestamp=truth[t].source_timestamp or data.as_of.isoformat(), reliability=1.0,
        )
        for i, t in enumerate(types)
    )
    return data.model_copy(update={
        "used": (*data.used, *added), "missing_documents": tuple(d for d in data.missing_documents if d not in types),
    })


def _correct_evidence(
    data: DecisionInput, truth: dict[str, TrueDocument], true_income: float | None
) -> DecisionInput | None:
    changed = False
    used: list[UsedEvidence] = []
    for ev in data.used:
        doc = truth.get(ev.doc_type)
        update: dict[str, Any] = {}
        if doc is not None and doc.income is not None and ev.content.get("income") != doc.income:
            update["content"] = {**ev.content, "income": doc.income}
        if doc is not None and doc.source_timestamp is not None and ev.source_timestamp != doc.source_timestamp:
            update["source_timestamp"] = doc.source_timestamp
        changed = changed or bool(update)
        used.append(ev.model_copy(update=update) if update else ev)
    stated = data.stated_income
    if true_income is not None and true_income != data.stated_income:
        stated, changed = true_income, True
    return data.model_copy(update={"used": tuple(used), "stated_income": stated}) if changed else None


def _final(data: DecisionInput, policy: PolicyConfig) -> str:
    return decide(data, policy).label.value


def _disagreeing_models(db: sqlite3.Connection, data: DecisionInput, tolerance: float) -> list[int]:
    """Used documents whose newest stored model interpretation gives an income that differs from the stored income."""
    found: list[int] = []
    for ev in data.used:
        stored = ev.content.get("income")
        items = repo.list_interpretations(db, ev.evidence_id) if ev.evidence_id > 0 else []
        value = items[-1].fields.get("income") if items else None
        if (
            isinstance(stored, int | float) and isinstance(value, int | float)
            and not isinstance(value, bool) and relative_difference(float(stored), float(value)) > tolerance
        ):
            found.append(ev.evidence_id)
    return found


def attribute(
    db: sqlite3.Connection, decision: DecisionRecord, outcome_id: int, observed: Observed | str, correct: bool,
    corrections: Corrections | None, policy: PolicyConfig, finding_policy: PolicyConfig, calibrator: CalibratorConfig,
) -> NewAttribution | None:
    """None for a decision that was right. Pure apart from reading the stored evidence."""
    if correct:
        return None
    label = decision.label.value
    right = acceptable_labels(label, observed)
    corrections = corrections or Corrections()
    truth = {d.doc_type: d for d in corrections.true_documents}
    tolerance = finding_policy.income_tolerance or 0.1
    max_age = finding_policy.max_document_age_days or 90

    base = attach_findings(assemble(db, decision.application_id, policy, decision.as_of), policy)
    replay_matches = _final(base, policy) == label
    variants: dict[Cause, DecisionInput | None] = {
        Cause.EVIDENCE_MISSING: _supply_missing(base, truth),
        Cause.EVIDENCE_WRONG_OR_STALE: _correct_evidence(base, truth, corrections.true_income),
    }
    sensitive = tuple(detect_all(base, tolerance / 2, max_age))
    variants[Cause.CONFLICT_UNDETECTED] = (
        base.model_copy(update={"findings": sensitive})
        if {(f.kind, f.evidence_ids) for f in sensitive} != {(f.kind, f.evidence_ids) for f in base.findings} else None
    )
    labels = {c: _final(v, policy) for c, v in variants.items() if v is not None}
    flips = [c for c in ORDER if c in labels and labels[c] in right]

    combined = False
    if corrections.outcome_unreliable:
        primary = Cause.OUTCOME_UNRELIABLE
    elif flips:
        primary = flips[0]
    else:
        everything = _supply_missing(base, truth) or base
        everything = _correct_evidence(everything, truth, corrections.true_income) or everything
        touched = [c for c in ORDER if c in labels and c != Cause.CONFLICT_UNDETECTED]
        if touched and everything is not base and _final(everything, policy) in right:
            primary, combined = touched[0], True  # only the corrections together move the decision
        else:
            primary = Cause.POLICY_RULE_ERROR
    secondary: Cause | None = next((c for c in flips if c != primary), None)
    record = get_confidence(db, decision.id)
    models = _disagreeing_models(db, base, tolerance)
    if secondary is None and record is not None and record.decision_confidence >= calibrator.band_high:
        secondary = Cause.CALIBRATION_ERROR
    if secondary is None and models:
        secondary = Cause.MODEL_JUDGMENT
    evidence: dict[str, Any] = {
        "replay_matches_stored": replay_matches, "stored_label": label, "observed": Observed(observed).value,
        "acceptable_labels": list(right), "combined": combined,
        "variants": {c.value: {"changed": c in labels, "label": labels.get(c)} for c in ORDER},
        "decision_confidence": record.decision_confidence if record else None,
        "model_disagreement_evidence_ids": models,
        "corrections_hash": payload_hash(corrections.model_dump(mode="json")),
        "as_of": date.isoformat(decision.as_of),
    }
    return NewAttribution(
        decision_id=decision.id, outcome_id=outcome_id, primary_cause=primary, secondary_cause=secondary,
        method_version=METHOD_VERSION, evidence=evidence,
    )
