# Error Attribution

Added in Issue #169 (`backend/app/feedback/attribute.py`, method `attribution-v1`). FR16 and FR17. Boundaries: deterministic, no model, no UI; true facts come only from an explicit `Corrections` object (simulated ground truth), never from model text or the outcome note; all outcomes are synthetic. Storage and API are Issue #170.

## Method
For a decision whose newest outcome says it was wrong, the stored evidence is reassembled under the recorded as-of date and rules version (as in replay) and the pure `decide` is rerun with one correction at a time. A correction that moves the decision into a label the outcome would have called right is a cause.

| Decision, result | Labels that would have been right |
|---|---|
| APPROVE, defaulted | REJECT or REFER |
| REJECT, repaid | APPROVE |
| REFER, reviewer approved | APPROVE |

Tried in this fixed order (so the result is deterministic):
1. `evidence_missing`: documents that existed but were missing or unverified are supplied.
2. `evidence_wrong_or_stale`: stored incomes, document dates and the stated income are replaced by the true ones.
3. `conflict_undetected`: conflict detection is rerun at half the income tolerance (the replayed change is stated in the evidence).
4. If no single correction flips the decision but all the corrections together do, the first changed cause is primary and `combined` is true.
5. `policy_rule_error`: nothing in the inputs explains it, so the rules gave the wrong verdict on right facts.
6. `outcome_unreliable`: a manual flag in the corrections; it takes the primary place and the first other cause becomes secondary.

The secondary cause is the next cause that also flips the decision. If none does: `calibration_error` when the decision was wrong with a decision confidence at or above the high band (a confidently wrong decision), else `model_judgment` when the newest stored interpretation of a used document gives an income that differs from the stored income beyond the tolerance.

The evidence JSON holds ids, labels, numbers and a hash of the corrections (never text): whether the replay reproduces the stored label, the acceptable labels, each variant's changed flag and resulting label, the decision confidence and the interpretation disagreements.

## Deviations from the Issue text (and why)
- `calibration_error` and `model_judgment` are secondary causes only. The decision never reads a model (FR6), and a wrong label is a label that a different input or rule would change, so neither can be the first reason a label changes. Both are reachable and tested as secondary causes.
- With no corrections the stored facts are taken as true, so a wrong decision is attributed to the rules. S5 (income overstated consistently everywhere) is therefore attributed to `evidence_wrong_or_stale` only when the true income is supplied; without it the engine blames the rules, which is a stated limit, not a finding about the rules.

## Limits
- The corrections are simulated ground truth. In real life nobody supplies them.
- Single corrections and one combination are tried; interactions beyond that are not.
- Half the tolerance is an arbitrary probe, not a measured better threshold.
- A right decision is never attributed, even if its confidence was off.
- Cases of the generator that the checks cannot see are attributed by elimination, so attribution accuracy is bounded by what the corrections say.
