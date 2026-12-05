"""The decision pipeline: a pure function from an assembled input and the rules to a decision (Issue #102).

No clock, no randomness, no database and no model in here: the same input and rules version always give the same
result (NFR3). Precedence, highest first:
1. a failed completeness rule (required evidence missing) gives REFER, even if a hard rule also fails (FR3);
2. a rule that cannot be applied gives REFER;
3. a failed hard rule gives REJECT;
4. otherwise APPROVE.
"""
from backend.app.decision.inputs import DecisionInput
from backend.app.decision.models import Label, NewDecision, Outcome, RuleResult
from backend.app.policy.config import PolicyConfig
from backend.app.policy.rules import REGISTRY, Rule, evaluate_all, kind_of

MISSING_EVIDENCE = "missing_evidence"
RULE_NOT_APPLICABLE = "rule_not_applicable"
HARD_RULE_FAILED = "hard_rule_failed"
ALL_RULES_PASSED = "all_rules_passed"


def _join(results: list[RuleResult]) -> str:
    return " ".join(r.explanation for r in results)


def decide(data: DecisionInput, config: PolicyConfig, rules: tuple[Rule, ...] = REGISTRY) -> NewDecision:
    results = evaluate_all(data.rule_input(), config, rules)
    failed = [r for r in results if r.outcome is Outcome.FAIL]
    failed_completeness = [r for r in failed if kind_of(r.rule_id, rules) == "completeness"]
    failed_hard = [r for r in failed if kind_of(r.rule_id, rules) == "hard"]
    not_applicable = [r for r in results if r.outcome is Outcome.NOT_APPLICABLE]
    if failed_completeness:
        label, code, reason = Label.REFER, MISSING_EVIDENCE, _join(failed_completeness)
    elif not_applicable:
        label, code, reason = Label.REFER, RULE_NOT_APPLICABLE, _join(not_applicable)
    elif failed_hard:
        label, code, reason = Label.REJECT, HARD_RULE_FAILED, _join(failed_hard)
    else:
        label, code, reason = Label.APPROVE, ALL_RULES_PASSED, "All rules passed."
    return NewDecision(
        application_id=data.application_id,
        label=label,
        reason_code=code,
        reason=reason,
        rules_version=config.version,
        as_of=data.as_of,
        snapshot=data.snapshot(),
        rule_results=results,
    )
