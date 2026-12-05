"""Typed records for audit events (migration 0006).

An event is a structured fact about one pipeline stage. The payload carries ids, versions, hashes and numbers; it must
not carry evidence free text, model output text or any private reasoning (AGENTS.md).
"""
import re
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

GENESIS_HASH = "0" * 64  # the previous hash of the first event
_HASH = re.compile(r"^[0-9a-f]{64}$")


class Stage(StrEnum):
    EVIDENCE_ASSEMBLED = "evidence_assembled"
    FINDINGS = "findings"
    RULES = "rules"
    CONFIDENCE = "confidence"
    DECISION = "decision"
    MODEL_CALL = "model_call"
    READ = "read"
    OUTCOME = "outcome"  # migration 0008 (Issue #166)
    ATTRIBUTION = "attribution"
    RECALIBRATION = "recalibration"


class NewAuditEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    stage: Stage
    payload: dict[str, Any]
    application_id: int | None = None
    decision_id: int | None = None


class AuditEvent(NewAuditEvent):
    id: int
    sequence: int = Field(ge=1)
    payload_hash: str
    previous_hash: str
    record_hash: str
    created_at: str

    @field_validator("payload_hash", "previous_hash", "record_hash")
    @classmethod
    def _sha256_hex(cls, value: str) -> str:
        if not _HASH.match(value):
            raise ValueError("must be 64 lowercase hex characters")
        return value
