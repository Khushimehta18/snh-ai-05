"""Typed records for the evidence data model (migration 0002). Raw evidence, verified status,
model interpretations and edges are separate types on purpose (FR4)."""
import re
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

_SHA256 = re.compile(r"^[0-9a-f]{64}$")


class Status(StrEnum):
    RAW = "raw"
    VERIFIED = "verified"
    REJECTED = "rejected"


class Relation(StrEnum):
    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    DUPLICATES = "duplicates"
    DERIVED_FROM = "derived_from"


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class NewApplication(_Record):
    external_ref: str | None = None
    stated_income: float = Field(gt=0)
    requested_amount: float = Field(gt=0)


class NewSource(_Record):
    name: str = Field(min_length=1)
    source_type: str = Field(min_length=1)
    reliability: float = Field(ge=0, le=1)
    reliability_basis: str = Field(min_length=1)


class NewEvidence(_Record):
    application_id: int
    source_id: int
    doc_type: str = Field(min_length=1)
    content: dict[str, Any]
    free_text: str = ""
    content_hash: str
    source_timestamp: str = Field(min_length=1)
    injection_flag: bool = False

    @model_validator(mode="after")
    def _hash_is_sha256(self) -> "NewEvidence":
        if not _SHA256.match(self.content_hash):
            raise ValueError("content_hash must be 64 lowercase hex characters")
        return self


class StatusEvent(_Record):
    evidence_id: int
    status: Status
    reason: str = Field(min_length=1)
    actor: str = Field(min_length=1)


class NewInterpretation(_Record):
    evidence_id: int
    fields: dict[str, Any]
    provider: str = Field(min_length=1)
    model: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    fell_back: bool = False


class NewEdge(_Record):
    application_id: int
    from_evidence_id: int
    to_evidence_id: int
    relation: Relation
    created_by: str = Field(min_length=1)

    @model_validator(mode="after")
    def _no_self_edge(self) -> "NewEdge":
        if self.from_evidence_id == self.to_evidence_id:
            raise ValueError("an edge cannot join evidence to itself")
        return self


class EvidenceRecord(NewEvidence):
    """Evidence as stored: adds the assigned id, receipt time and the current status (latest event)."""

    id: int
    retrieved_at: str
    status: Status
    source_name: str
    reliability: float
    reliability_basis: str


class InterpretationRecord(NewInterpretation):
    id: int
    created_at: str


class EdgeRecord(NewEdge):
    id: int
    created_at: str


class ApplicationRecord(NewApplication):
    id: int
    created_at: str


class IngestDocument(_Record):
    """One document of a submission, with the source it came from."""

    doc_type: str = Field(min_length=1)
    content: dict[str, Any]
    free_text: str = Field(default="", max_length=20000)
    source_timestamp: str = Field(min_length=1)
    injection_flag: bool = False
    source: NewSource
