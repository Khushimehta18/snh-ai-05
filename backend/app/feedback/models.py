"""Typed records for outcomes and error attributions (migration 0007).

All outcomes in this project are synthetic. The source note is untrusted text: nothing here or elsewhere reads it to
decide anything, and it is never sent to a model or written to the audit trail (hashes and ids only).
"""
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Observed(StrEnum):
    REPAID = "repaid"
    DEFAULTED = "defaulted"
    REVIEWER_APPROVE = "reviewer_approve"  # for a REFER: the human reviewer's final call
    REVIEWER_REJECT = "reviewer_reject"


class ReportedBy(StrEnum):
    HUMAN = "human"
    CODE = "code"
    SIMULATED = "simulated"


class Cause(StrEnum):
    EVIDENCE_MISSING = "evidence_missing"
    EVIDENCE_WRONG_OR_STALE = "evidence_wrong_or_stale"
    CONFLICT_UNDETECTED = "conflict_undetected"
    POLICY_RULE_ERROR = "policy_rule_error"
    MODEL_JUDGMENT = "model_judgment"
    CALIBRATION_ERROR = "calibration_error"
    OUTCOME_UNRELIABLE = "outcome_unreliable"


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class NewOutcome(_Record):
    decision_id: int = Field(ge=1)
    observed: Observed
    reported_by: ReportedBy
    reported_at: str = Field(min_length=1)
    simulated: bool
    source_note: str = Field(default="", max_length=200)

    @model_validator(mode="after")
    def _simulated_source(self) -> "NewOutcome":
        if self.reported_by is ReportedBy.SIMULATED and not self.simulated:
            raise ValueError("a simulated reporter requires simulated=true")
        return self


class OutcomeRecord(NewOutcome):
    id: int
    created_at: str


class NewAttribution(_Record):
    decision_id: int = Field(ge=1)
    outcome_id: int = Field(ge=1)
    primary_cause: Cause
    secondary_cause: Cause | None = None
    method_version: str = Field(min_length=1)
    evidence: dict[str, Any]

    @model_validator(mode="after")
    def _distinct_causes(self) -> "NewAttribution":
        if self.secondary_cause is self.primary_cause:
            raise ValueError("the secondary cause must differ from the primary cause")
        return self


class AttributionRecord(NewAttribution):
    id: int
    created_at: str
