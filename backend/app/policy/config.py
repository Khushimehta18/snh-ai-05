"""Versioned policy configuration. Thresholds live in a JSON file, never in code (FR2)."""
import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

DEFAULT_CONFIG_PATH = Path(__file__).parent / "rules_v1.json"
V2_CONFIG_PATH = Path(__file__).parent / "rules_v2.json"


class PolicyConfigError(Exception):
    """The policy file is missing, unreadable or invalid. The app refuses to start with it."""


class PolicyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: str = Field(min_length=1)
    status: str = Field(min_length=1)  # says whether the thresholds are reviewed or still proposals
    basis: str = Field(min_length=1)
    max_loan_to_income: float = Field(gt=0, le=10)
    min_income: float = Field(ge=0)
    required_documents: tuple[str, ...] = Field(min_length=1)
    # Phase 6 (rules-v2). Both null means a v1 style config: no conflict or freshness rules are run.
    income_tolerance: float | None = Field(default=None, gt=0, lt=1)  # relative difference allowed between incomes
    max_document_age_days: int | None = Field(default=None, gt=0)  # older documents are stale at the as-of date

    @model_validator(mode="after")
    def _both_or_neither(self) -> "PolicyConfig":
        if (self.income_tolerance is None) != (self.max_document_age_days is None):
            raise ValueError("income_tolerance and max_document_age_days must be set together")
        return self

    @property
    def checks_findings(self) -> bool:
        """True when the config asks for conflict and freshness rules (rules-v2 and later)."""
        return self.income_tolerance is not None

    @field_validator("required_documents")
    @classmethod
    def _unique(cls, v: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(v)) != len(v) or any(not d for d in v):
            raise ValueError("required_documents must be non-empty and contain no duplicates")
        return v


def load_config(path: str | Path = DEFAULT_CONFIG_PATH) -> PolicyConfig:
    try:
        return PolicyConfig.model_validate(json.loads(Path(path).read_text()))
    except (OSError, json.JSONDecodeError) as exc:
        raise PolicyConfigError(f"cannot read policy config {str(path)!r}: {exc}") from exc
    except ValidationError as exc:
        problems = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
        raise PolicyConfigError(f"invalid policy config {str(path)!r}: {problems}") from exc
