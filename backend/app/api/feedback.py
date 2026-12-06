"""Outcomes for decisions (Issue #167, FR15). All outcomes here are synthetic; `simulated` defaults to true."""
from pathlib import Path

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.app.api.params import PathId
from backend.app.db.connection import session
from backend.app.decision import repository as decisions
from backend.app.errors import AppError
from backend.app.feedback import repository as repo
from backend.app.feedback.attribute import Corrections
from backend.app.feedback.config import OutcomeRules
from backend.app.feedback.models import AttributionRecord, NewOutcome, Observed, OutcomeRecord, ReportedBy
from backend.app.feedback.outcomes import correctness, ingest_outcome, now
from backend.app.feedback.recalibrate import Recalibration
from backend.app.feedback.summary import Summary, summarize
from backend.app.policy.config import PolicyConfig

router = APIRouter(tags=["feedback"])


class OutcomeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    observed: Observed
    reported_by: ReportedBy = ReportedBy.HUMAN
    simulated: bool = True
    source_note: str = Field(default="", max_length=200)  # untrusted text; stored, never read by a rule or model
    reported_at: str | None = None  # defaults to now (UTC)
    corrections: Corrections | None = None  # simulated ground truth for attribution; numbers and ids only

    @model_validator(mode="after")
    def _simulated_reporter(self) -> "OutcomeIn":
        if self.reported_by is ReportedBy.SIMULATED and not self.simulated:
            raise ValueError("a simulated reporter requires simulated=true")
        return self


class OutcomeOut(BaseModel):
    outcome: OutcomeRecord
    decision_label: str
    correct: bool
    supersedes_outcome_id: int | None = None
    recalibration: Recalibration | None = None  # the bucket update this report caused (POST only)
    attribution: AttributionRecord | None = None  # why the decision was wrong; None when it was right
    history: list[OutcomeRecord]  # every report for the decision, oldest first; the last is current


class Pending(BaseModel):
    count: int
    decision_ids: list[int]


def _db_path(request: Request) -> str:
    path: str = request.app.state.settings.database_path
    return path


def _rules(request: Request) -> OutcomeRules:
    rules: OutcomeRules = request.app.state.outcome_rules
    return rules


def _finding_policy(request: Request) -> PolicyConfig:
    state = request.app.state
    policy: PolicyConfig = state.policies[state.default_rules_version]
    return policy if policy.checks_findings else state.policies["rules-v2"]  # as the decision endpoint does


def _anchor(request: Request) -> Path | None:
    path: Path | None = request.app.state.anchor_path
    return path


@router.post("/decisions/{decision_id}/outcome", status_code=201)
def report_outcome(decision_id: PathId, body: OutcomeIn, request: Request) -> OutcomeOut:
    new = NewOutcome(
        decision_id=decision_id, observed=body.observed, reported_by=body.reported_by, simulated=body.simulated,
        source_note=body.source_note, reported_at=body.reported_at or now(),
    )
    with session(_db_path(request)) as db:
        state = request.app.state
        result = ingest_outcome(
            db, new, _rules(request), state.calibrator, state.policies, _finding_policy(request), body.corrections,
            _anchor(request),
        )
        return OutcomeOut(
            outcome=result.outcome, decision_label=result.decision_label, correct=result.correct,
            supersedes_outcome_id=result.supersedes_outcome_id, recalibration=result.recalibration,
            attribution=result.attribution,
            history=repo.list_outcomes(db, decision_id),
        )


@router.get("/decisions/{decision_id}/outcome")
def read_outcome(decision_id: PathId, request: Request) -> OutcomeOut:
    with session(_db_path(request)) as db:
        decision = decisions.get_decision(db, decision_id)
        if decision is None:
            raise AppError("not_found", f"decision {decision_id} not found", 404)
        history = repo.list_outcomes(db, decision_id)
        if not history:
            raise AppError("pending", f"decision {decision_id} has no outcome yet", 404)
        label = decision.label.value
        supersedes = history[-2].id if len(history) > 1 else None
        return OutcomeOut(
            attribution=repo.attribution_for_outcome(db, history[-1].id),
            outcome=history[-1], decision_label=label,
            correct=correctness(label, history[-1].observed, _rules(request)),
            supersedes_outcome_id=supersedes, history=history,
        )


@router.get("/feedback/pending")
def pending(request: Request) -> Pending:
    with session(_db_path(request)) as db:
        ids = repo.pending_decisions(db)
    return Pending(count=len(ids), decision_ids=ids)


@router.get("/decisions/{decision_id}/attribution")
def read_attribution(decision_id: PathId, request: Request) -> AttributionRecord:
    """The attribution of the decision's newest outcome. 404 when the decision is pending or was right."""
    with session(_db_path(request)) as db:
        if decisions.get_decision(db, decision_id) is None:
            raise AppError("not_found", f"decision {decision_id} not found", 404)
        history = repo.list_outcomes(db, decision_id)
        if not history:
            raise AppError("pending", f"decision {decision_id} has no outcome yet", 404)
        found = repo.attribution_for_outcome(db, history[-1].id)
        if found is None:
            raise AppError("no_attribution", f"decision {decision_id} was right under its newest outcome", 404)
        return found


@router.get("/feedback/summary")
def feedback_summary(request: Request) -> Summary:
    with session(_db_path(request)) as db:
        return summarize(db, _rules(request))
