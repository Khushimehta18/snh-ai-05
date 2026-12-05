"""The decision pipeline: a pure function from an assembled input and the rules to a decision (Issue #102).

No clock, no randomness, no database and no model in here: the same input and rules version always give the same
result (NFR3). Precedence, highest first:
1. a failed completeness rule (required evidence missing) gives REFER, even if a hard rule also fails (FR3);
2. a failed freshness rule (a required document is stale, rules-v2) gives REFER;
3. a failed conflict rule (an unresolved high-impact conflict, rules-v2) gives REFER (FR3), even if a hard rule fails;
4. a rule that cannot be applied gives REFER;
5. a failed hard rule gives REJECT;
6. otherwise APPROVE.
Which rules run depends on the config: a v1 style config runs the three Phase 5 rules, a v2 config runs five.
"""
from backend.app.decision.inputs import DecisionInput
from backend.app.decision.models import Label, NewDecision, Outcome, RuleResult
from backend.app.policy.config import PolicyConfig
from backend.app.policy.rules import Rule, evaluate_all, kind_of, rules_for

MISSING_EVIDENCE = "missing_evidence"
STALE_EVIDENCE = "stale_evidence"
UNRESOLVED_CONFLICT = "unresolved_conflict"
RULE_NOT_APPLICABLE = "rule_not_applicable"
HARD_RULE_FAILED = "hard_rule_failed"
ALL_RULES_PASSED = "all_rules_passed"


def _join(results: list[RuleResult]) -> str:
    return " ".join(r.explanation for r in results)


def decide(data: DecisionInput, config: PolicyConfig, rules: tuple[Rule, ...] | None = None) -> NewDecision:
    rules = rules if rules is not None else rules_for(config)
    results = evaluate_all(data.rule_input(), config, rules)
    failed = [r for r in results if r.outcome is Outcome.FAIL]

    def failed_of(kind: str) -> list[RuleResult]:
        return [r for r in failed if kind_of(r.rule_id, rules) == kind]

    failed_completeness, failed_fresh = failed_of("completeness"), failed_of("freshness")
    failed_conflict, failed_hard = failed_of("conflict"), failed_of("hard")
    not_applicable = [r for r in results if r.outcome is Outcome.NOT_APPLICABLE]
    if failed_completeness:
        label, code, reason = Label.REFER, MISSING_EVIDENCE, _join(failed_completeness)
    elif failed_fresh:
        label, code, reason = Label.REFER, STALE_EVIDENCE, _join(failed_fresh)
    elif failed_conflict:
        label, code, reason = Label.REFER, UNRESOLVED_CONFLICT, _join(failed_conflict)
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
