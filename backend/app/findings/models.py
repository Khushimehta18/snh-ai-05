"""Typed records for findings (migration 0005): things a deterministic check noticed about evidence."""
from datetime import date
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class FindingKind(StrEnum):
    INCOME_MISMATCH = "income_mismatch"
    EMPLOYER_MISMATCH = "employer_mismatch"
    TEMPORAL = "temporal"
    STALE = "stale"
    DUPLICATE = "duplicate"


class Severity(StrEnum):
    HIGH = "high"
    LOW = "low"


class NewFinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    application_id: int
    kind: FindingKind
    severity: Severity
    evidence_ids: tuple[int, ...] = Field(min_length=1)
    details: dict[str, Any]
    detector_version: str = Field(min_length=1)
    as_of: date

    @property
    def evidence_key(self) -> str:
        """The same evidence in any order gives the same key, which is what makes a rerun a no-op."""
        return ",".join(str(i) for i in sorted(set(self.evidence_ids)))


class FindingRecord(NewFinding):
    id: int
    created_at: str
