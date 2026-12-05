"""Policy rules as typed functions in a registry (decision D5, FR2).

Each rule returns a RuleResult with the inputs it used. A rule has a kind:
- `hard`: a failure means the application is rejected.
- `completeness`: a failure means a human must look (REFER), because evidence is missing.
Rules read numbers and document types only, never evidence text.
"""
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.app.decision.models import Outcome, RuleResult
from backend.app.policy.config import PolicyConfig


class RuleInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    stated_income: float = Field(gt=0)
    requested_amount: float = Field(gt=0)
    missing_documents: tuple[str, ...] = ()


@dataclass(frozen=True)
class Rule:
    id: str
    kind: Literal["hard", "completeness"]
    evaluate: Callable[[RuleInput, PolicyConfig], RuleResult]


def _result(cfg: PolicyConfig, rule_id: str, ok: bool, inputs: dict[str, object], explanation: str) -> RuleResult:
    return RuleResult(
        rule_id=rule_id, rule_version=cfg.version, outcome=Outcome.PASS if ok else Outcome.FAIL,
        inputs=inputs, explanation=explanation,
    )


def loan_to_income(data: RuleInput, cfg: PolicyConfig) -> RuleResult:
    ratio = data.requested_amount / data.stated_income
    return _result(
        cfg, "loan_to_income", ratio <= cfg.max_loan_to_income,
        {"requested_amount": data.requested_amount, "stated_income": data.stated_income,
         "ratio": round(ratio, 4), "max_loan_to_income": cfg.max_loan_to_income},
        f"Requested amount is {ratio:.2f} times stated income; the limit is {cfg.max_loan_to_income}.",
    )


def min_income(data: RuleInput, cfg: PolicyConfig) -> RuleResult:
    return _result(
        cfg, "min_income", data.stated_income >= cfg.min_income,
        {"stated_income": data.stated_income, "min_income": cfg.min_income},
        f"Stated income is {data.stated_income:.0f}; the minimum is {cfg.min_income:.0f}.",
    )


def required_documents(data: RuleInput, cfg: PolicyConfig) -> RuleResult:
    missing = list(data.missing_documents)
    return _result(
        cfg, "required_documents", not missing,
        {"required": list(cfg.required_documents), "missing": missing},
        "All required documents are verified." if not missing else f"Missing verified documents: {', '.join(missing)}.",
    )


REGISTRY: tuple[Rule, ...] = (
    Rule("required_documents", "completeness", required_documents),
    Rule("loan_to_income", "hard", loan_to_income),
    Rule("min_income", "hard", min_income),
)


def evaluate_all(data: RuleInput, cfg: PolicyConfig, rules: tuple[Rule, ...] = REGISTRY) -> tuple[RuleResult, ...]:
    """Every rule is evaluated and every result is returned, in registry order."""
    return tuple(rule.evaluate(data, cfg) for rule in rules)


def kind_of(rule_id: str, rules: tuple[Rule, ...] = REGISTRY) -> str:
    for rule in rules:
        if rule.id == rule_id:
            return rule.kind
    raise KeyError(rule_id)
