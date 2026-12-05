"""Simulated outcomes and planted error causes (Issue #171). Everything here is SIMULATED.

No real loan exists in this project, so outcomes come from a stated rule over the generator's planted facts. The rule is
written here apart from the decision engine so that it can disagree with it:

    oracle label   REFER if a document is missing, conflicting or stale; else REJECT if the TRUE income is below the
                   minimum or the amount is above the allowed share of the TRUE income; else APPROVE
    outcome        APPROVE decision: repaid if the oracle says APPROVE, else defaulted
                   REJECT decision:  defaulted if the oracle says REJECT or REFER, else repaid   (counterfactual)
                   REFER decision:   reviewer_approve if the oracle says APPROVE, else reviewer_reject
    noise          with probability `flip` the result is swapped for the other allowed one (seeded per application)

The oracle reads the planted labels and the true income, which the code under test never reads. Results therefore test
the machinery, not real calibration or real defaults. Planted cases give wrong decisions with a known cause so that
attribution accuracy can be scored; `visible` is false for cases the method cannot see (it is not given the truth).
"""
import random
from datetime import date

from pydantic import BaseModel, ConfigDict

from backend.app.evidence import generator as g
from backend.app.feedback.attribute import Corrections, TrueDocument
from backend.app.feedback.models import Cause, Observed
from backend.app.policy.config import PolicyConfig

FLIP = 0.1  # the same noise as the Phase 6 evaluation
FRESH = "2026-11-20"  # the date of a document that really existed, for corrections


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SimulatedOutcome(_Frozen):
    key: str
    oracle: str  # APPROVE, REJECT or REFER
    observed: Observed
    flipped: bool
    simulated: bool = True  # always


def oracle_label(app: g.SyntheticApplication, policy: PolicyConfig) -> str:
    if app.labels.missing or app.labels.conflicts or app.labels.stale:
        return "REFER"
    if app.true_income < policy.min_income or app.requested_amount > policy.max_loan_to_income * app.true_income:
        return "REJECT"
    return "APPROVE"


def _result(decision_label: str, oracle: str) -> Observed:
    if decision_label == "APPROVE":
        return Observed.REPAID if oracle == "APPROVE" else Observed.DEFAULTED
    if decision_label == "REJECT":
        return Observed.DEFAULTED if oracle in ("REJECT", "REFER") else Observed.REPAID
    return Observed.REVIEWER_APPROVE if oracle == "APPROVE" else Observed.REVIEWER_REJECT


_OTHER = {
    Observed.REPAID: Observed.DEFAULTED, Observed.DEFAULTED: Observed.REPAID,
    Observed.REVIEWER_APPROVE: Observed.REVIEWER_REJECT, Observed.REVIEWER_REJECT: Observed.REVIEWER_APPROVE,
}


def simulate_outcome(
    app: g.SyntheticApplication, decision_label: str, policy: PolicyConfig, seed: int, flip: float = FLIP
) -> SimulatedOutcome:
    oracle = oracle_label(app, policy)
    observed = _result(decision_label, oracle)
    flipped = random.Random(f"{seed}:{app.key}").random() < flip
    return SimulatedOutcome(
        key=app.key, oracle=oracle, observed=_OTHER[observed] if flipped else observed, flipped=flipped
    )


def corrections_for(app: g.SyntheticApplication) -> Corrections:
    """The true facts of a generated application: its true income, and each planted problem put right."""
    docs: dict[str, TrueDocument] = {}
    for d in app.documents:
        income = app.true_income if d.doc_type in ("payslip", "bank_statement") else None
        docs[d.doc_type] = TrueDocument(doc_type=d.doc_type, income=income, source_timestamp=FRESH)
    for t in app.labels.missing:  # the document existed and was not supplied
        docs[t] = TrueDocument(
            doc_type=t, income=app.true_income if t in ("payslip", "bank_statement") else None, source_timestamp=FRESH
        )
    return Corrections(true_income=app.true_income, true_documents=tuple(docs.values()))


class PlantedCase(_Frozen):
    key: str
    app: g.SyntheticApplication
    observed: Observed
    corrections: Corrections | None
    expected: Cause
    visible: bool  # False when the method is not given what it would need (a stated limit)


def _doc_set(app: g.SyntheticApplication, **income: float) -> g.SyntheticApplication:
    docs = tuple(
        d.model_copy(update={"content": {**d.content, "income": income[d.doc_type]}}) if d.doc_type in income else d
        for d in app.documents
    )
    return app.model_copy(update={"documents": docs})


def planted_cases(seed: int) -> list[PlantedCase]:
    """Wrong decisions with a known cause. The same seed always gives the same cases."""
    rng = random.Random(seed)
    s1, _, _, _, s5 = g.core_scenarios()
    cases: list[PlantedCase] = []

    for t in g.REQUIRED:  # evidence_missing: a required document is absent and the reviewer finds it fine
        kept = tuple(d for d in s1.documents if d.doc_type != t)
        app = s1.model_copy(update={"key": f"P-missing-{t}", "documents": kept})
        truth = Corrections(true_documents=(TrueDocument(
            doc_type=t, income=60000.0 if t != "id_document" else None, source_timestamp=FRESH),))
        cases.append(PlantedCase(
            key=app.key, app=app, observed=Observed.REVIEWER_APPROVE, corrections=truth,
            expected=Cause.EVIDENCE_MISSING, visible=True,
        ))
    for i, true_income in enumerate((38000.0, 40000.0, 42000.0, 44000.0)):  # evidence_wrong_or_stale: S5 shape
        app = _doc_set(s5.model_copy(update={"key": f"P-wrong-{i}", "true_income": true_income}))
        truth = Corrections(true_income=true_income, true_documents=(
            TrueDocument(doc_type="payslip", income=true_income),
            TrueDocument(doc_type="bank_statement", income=true_income),
        ))
        cases.append(PlantedCase(
            key=app.key, app=app, observed=Observed.DEFAULTED, corrections=truth,
            expected=Cause.EVIDENCE_WRONG_OR_STALE, visible=True,
        ))
        cases.append(PlantedCase(  # the same applicant without the truth: the method cannot see it
            key=f"P-wrong-blind-{i}", app=app, observed=Observed.DEFAULTED, corrections=None,
            expected=Cause.EVIDENCE_WRONG_OR_STALE, visible=False,
        ))
    for i in range(4):  # conflict_undetected: bank income 5 to 9 percent below the payslip, within the tolerance
        bank = round(60000 * rng.uniform(0.91, 0.95) / 100) * 100.0
        app = _doc_set(s1.model_copy(update={"key": f"P-conflict-{i}"}), bank_statement=bank)
        cases.append(PlantedCase(
            key=app.key, app=app, observed=Observed.DEFAULTED, corrections=None,
            expected=Cause.CONFLICT_UNDETECTED, visible=True,
        ))
    for i, amount in enumerate((10000.0, 15000.0, 20000.0, 25000.0)):  # policy_rule_error: right facts, loan defaults
        app = s1.model_copy(update={"key": f"P-policy-{i}", "requested_amount": amount})
        cases.append(PlantedCase(
            key=app.key, app=app, observed=Observed.DEFAULTED, corrections=None,
            expected=Cause.POLICY_RULE_ERROR, visible=True,
        ))
    for i in range(3):  # outcome_unreliable: the label itself is flagged
        app = s1.model_copy(update={"key": f"P-unreliable-{i}"})
        cases.append(PlantedCase(
            key=app.key, app=app, observed=Observed.DEFAULTED, corrections=Corrections(outcome_unreliable=True),
            expected=Cause.OUTCOME_UNRELIABLE, visible=True,
        ))
    return cases


def planted_as_of() -> date:
    return g.AS_OF
