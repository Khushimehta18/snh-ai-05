# Simulated Outcomes and Planted Causes

Added in Issue #171 (`backend/app/feedback/simulate.py`). Everything here is SIMULATED: no real loan exists in this project, and these numbers test the machinery, not real defaults or real calibration. Boundaries: no UI, no model, no fairness claim.

## Outcome rule (written apart from the decision engine so it can disagree with it)
Oracle label from the generator's planted facts and the TRUE income (which the code under test never reads): REFER if a document is missing, conflicting or stale; else REJECT if the true income is below the minimum or the amount is above the allowed share of it; else APPROVE.

| Decision | Result |
|---|---|
| APPROVE | `repaid` if the oracle says APPROVE, else `defaulted` |
| REJECT | `defaulted` if the oracle says REJECT or REFER, else `repaid` (counterfactual: only valid as simulated) |
| REFER | `reviewer_approve` if the oracle says APPROVE, else `reviewer_reject` |

With probability 0.1 (seeded per application and seed, the noise of the Phase 6 evaluation) the result is swapped for the other allowed one. The same seed always gives the same outcomes (tested). Every record carries `simulated = true`.

## Corrections
`corrections_for(app)` returns the true income and each planted problem put right (missing documents supplied, incomes set to the true income, fresh dates) as an explicit `Corrections` object for attribution.

## Planted cases (wrong decisions with a known cause)
`planted_cases(seed)` gives, for the visible cases: three `evidence_missing` (each required document removed, the reviewer approves), four `evidence_wrong_or_stale` (S5 shape, true income 38000 to 44000, truth supplied), four `conflict_undetected` (bank income 5 to 9 percent below the payslip, inside the 10 percent tolerance), four `policy_rule_error` (right facts, the loan defaults), three `outcome_unreliable` (flagged). It also gives four blind cases: the same S5 shape with no truth supplied, which the method cannot see and attributes to `policy_rule_error`. They are kept to show the gap. Tests (seed 20261205, measured): every visible case is attributed to its planted cause (18 of 18) and the four blind cases are not (4 of 4 missed); every planted case is a wrong decision under the outcome rules.

## Limits
- `calibration_error` and `model_judgment` are secondary-only causes and have no planted primary cases.
- The planted variants are few and hand-built; they show each path works, not how often each cause occurs.
- The oracle shares assumptions with the generator, and a seeded 10 percent flip stands in for noise; real outcome patterns are not represented.
- Reviewers are treated as reading ground truth; real reviewers can be wrong, which `outcome_unreliable` only flags manually.
