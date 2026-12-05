# Decision Pipeline

Added in Issue #102 (`backend/app/decision/pipeline.py`). Requirements FR3 (APPROVE, REJECT or REFER) and NFR3 (the same stored inputs and versions give the same result).

## What it does
`decide(input, config)` runs every rule on the assembled `DecisionInput` and returns a `NewDecision`: the label, a stable `reason_code`, a plain `reason`, the rules version, the as-of date, the snapshot and every rule result. It is a pure function: no clock, no randomness, no database and no model. The as-of date is an argument.

## Precedence
1. A failed completeness rule (a required document has no verified item) gives **REFER** with code `missing_evidence`, even when a hard rule also fails. FR3 makes REFER mandatory when required evidence is missing, and a rejection on partial evidence would hide the gap. The failed hard rule is still reported in the rule results.
2. A rule that cannot be applied (`not_applicable`) gives **REFER** with code `rule_not_applicable`: the engine abstains rather than guess. No current rule returns it; a test uses a stand-in rule.
3. A failed hard rule gives **REJECT** with code `hard_rule_failed`.
4. Otherwise **APPROVE** with code `all_rules_passed`.

## Limits
The decision depends on the stated income and the checklist only. It does not compare the stated income with bank data, stale documents or duplicates (Phase 6), so an application like S2 can be approved. Thresholds are proposals pending the contributor's review (`policy-rules.md`). The result is a rule outcome, not a judgment about lending quality, and says nothing about confidence (Phase 6).

## Tests
Each label, the precedence of missing evidence over a failed hard rule, abstention on a rule that cannot be applied, result order, identical output on repeated runs, a different rules version visible in the output, and the threshold boundaries (measured by unit tests, in `backend/tests/test_decision_pipeline.py`).
