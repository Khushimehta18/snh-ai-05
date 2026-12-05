"""Versioned confidence configuration. Weights live in a JSON file, never in code."""
import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

DEFAULT_CONFIDENCE_PATH = Path(__file__).parent / "confidence_v1.json"


class ConfidenceConfigError(Exception):
    """The confidence file is missing, unreadable or invalid. The app refuses to start with it."""


class ConfidenceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: str = Field(min_length=1)  # the evidence confidence formula version
    status: str = Field(min_length=1)  # says whether the numbers are reviewed or still proposals
    basis: str = Field(min_length=1)
    conflict_penalty_high: float = Field(gt=0, lt=1)  # factor applied per high severity finding
    conflict_penalty_low: float = Field(gt=0, lt=1)  # factor applied per low severity finding

    @model_validator(mode="after")
    def _high_is_worse(self) -> "ConfidenceConfig":
        if self.conflict_penalty_high > self.conflict_penalty_low:
            raise ValueError("a high severity finding must not be penalised less than a low severity one")
        return self


def load_confidence_config(path: str | Path = DEFAULT_CONFIDENCE_PATH) -> ConfidenceConfig:
    try:
        return ConfidenceConfig.model_validate(json.loads(Path(path).read_text()))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfidenceConfigError(f"cannot read confidence config {str(path)!r}: {exc}") from exc
    except ValidationError as exc:
        problems = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
        raise ConfidenceConfigError(f"invalid confidence config {str(path)!r}: {problems}") from exc
