"""Typed records for stored decisions (migration 0003). The label is REFER, not NEEDS_REVIEW (requirements FR3)."""
from datetime import date
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Label(StrEnum):
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    REFER = "REFER"


class Outcome(StrEnum):
    PASS = "pass"
    FAIL = "fail"
    NOT_APPLICABLE = "not_applicable"


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class RuleResult(_Record):
    rule_id: str = Field(min_length=1)
    rule_version: str = Field(min_length=1)
    outcome: Outcome
    inputs: dict[str, Any]
    explanation: str


class NewDecision(_Record):
    application_id: int
    label: Label
    reason_code: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    rules_version: str = Field(min_length=1)
    as_of: date
    snapshot: dict[str, Any]
    rule_results: tuple[RuleResult, ...] = Field(min_length=1)


class DecisionRecord(NewDecision):
    id: int
    created_at: str
