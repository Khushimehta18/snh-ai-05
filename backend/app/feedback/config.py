"""Versioned outcome rules: what counts as a correct decision. A JSON file, never code (like the other configs)."""
import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

DEFAULT_OUTCOME_RULES_PATH = Path(__file__).parent / "outcome_rules_v1.json"
LABELS = ("APPROVE", "REJECT", "REFER")


class OutcomeRulesError(Exception):
    """The outcome rules file is missing, unreadable or invalid. The app refuses to start with it."""


class OutcomeRules(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: str = Field(min_length=1)
    status: str = Field(min_length=1)
    basis: str = Field(min_length=1)
    correct: dict[str, list[str]]  # per label: the observed results that mean the decision was right
    allowed: dict[str, list[str]]  # per label: the observed results that may be reported at all
    counterfactual_labels: list[str]  # labels whose outcome cannot be observed for real, so only simulated is accepted

    @model_validator(mode="after")
    def _consistent(self) -> "OutcomeRules":
        for mapping in (self.correct, self.allowed):
            if set(mapping) != set(LABELS):
                raise ValueError(f"every label of {LABELS} needs an entry")
        for label in LABELS:
            if not set(self.correct[label]) <= set(self.allowed[label]):
                raise ValueError(f"correct results of {label} must be allowed results")
            if not self.correct[label]:
                raise ValueError(f"{label} needs at least one correct result")
        if not set(self.counterfactual_labels) <= set(LABELS):
            raise ValueError("unknown label in counterfactual_labels")
        return self


def load_outcome_rules(path: str | Path = DEFAULT_OUTCOME_RULES_PATH) -> OutcomeRules:
    try:
        return OutcomeRules.model_validate(json.loads(Path(path).read_text()))
    except (OSError, json.JSONDecodeError) as exc:
        raise OutcomeRulesError(f"cannot read outcome rules {str(path)!r}: {exc}") from exc
    except ValidationError as exc:
        problems = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
        raise OutcomeRulesError(f"invalid outcome rules {str(path)!r}: {problems}") from exc
