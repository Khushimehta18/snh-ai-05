"""Typed records for confidence (migration 0005). The components stay separate fields, never one blended number."""
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ConfidenceComponents(_Record):
    """Each in [0, 1]; a value of 1 means nothing lowers confidence on that dimension."""

    reliability: float = Field(ge=0, le=1)  # how reliable the sources of the used evidence are
    coverage: float = Field(ge=0, le=1)  # share of required documents that are verified
    freshness: float = Field(ge=0, le=1)  # how recent the used evidence is
    consistency: float = Field(ge=0, le=1)  # lowered by each conflict or other finding


class NewConfidence(_Record):
    decision_id: int
    evidence_confidence: float = Field(ge=0, le=1)
    decision_confidence: float = Field(ge=0, le=1)
    components: ConfidenceComponents
    bucket: str = Field(min_length=1)
    formula_version: str = Field(min_length=1)
    calibrator_version: str = Field(min_length=1)
    prior_alpha: float = Field(gt=0)
    prior_beta: float = Field(gt=0)
    bucket_correct: int = Field(ge=0)
    bucket_total: int = Field(ge=0)

    def model_post_init(self, __context: object) -> None:
        if self.bucket_total < self.bucket_correct:
            raise ValueError("bucket_total cannot be less than bucket_correct")

    @model_validator(mode="before")
    @classmethod
    def _accept_own_output(cls, data: Any) -> Any:
        """`calibrated` is computed and serialised; drop it on input so a stored or exported record reads back."""
        if isinstance(data, dict) and "calibrated" in data:
            return {k: v for k, v in data.items() if k != "calibrated"}
        return data

    @computed_field  # type: ignore[prop-decorator]
    @property
    def calibrated(self) -> bool:
        """False until at least one outcome has updated the bucket: the value is then the prior."""
        return self.bucket_total > 0


class ConfidenceRecord(NewConfidence):
    id: int
    created_at: str


class CalibrationState(_Record):
    bucket: str = Field(min_length=1)
    correct: int = Field(ge=0)
    total: int = Field(ge=0)
    calibrator_version: str = Field(min_length=1)

    def model_post_init(self, __context: object) -> None:
        if self.total < self.correct:
            raise ValueError("total cannot be less than correct")
