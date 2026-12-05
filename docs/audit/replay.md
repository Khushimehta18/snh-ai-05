# Replay

Added in Issue #147 (`backend/app/audit/replay.py`). Requirement FR12; spike 5 in `docs/feasibility/spike-results.md`; the data-and-evaluation plan requires an exact match for replay fidelity. Replay reads and never writes.

## What it does
`replay(db, decision_id, policies, rules_version=None)` runs three checks and names every difference:
1. **Evidence**: the stored evidence still hashes to what the trace recorded (`evidence_hash:<id>`).
2. **Decision**: the decision rebuilt from the stored evidence, under the recorded rules version and as-of date, equals the stored decision field by field (`label`, `reason_code`, `reason`, `rules_version`, `as_of`, `rule_results`, `snapshot`), and its input hash equals the traced one (`input_hash`).
3. **Trace**: the traced decision stage agrees with the stored decision (`trace_decision`).

Result statuses: `match`, `mismatch`, `version_changed` (replayed under another rules version, with the fields that change, which is not a mismatch), `no_trace`, `decision_not_found`, `rules_version_unknown`.

## Measured by unit tests
- S1 to S5 under `rules-v1` and `rules-v2` replay exactly (10 of 10), and 60 generated applications replay exactly (seed 20261205).
- Edited stored evidence text is a mismatch naming the evidence id; edited evidence content that changes the outcome names `label` and `reason_code`; an edited stored decision names `label` and `trace_decision`; evidence rejected after the decision is reported as `input_hash`.
- A `rules-v1` decision of S2 replayed under `rules-v2` is `version_changed` (APPROVE becomes REFER); replaying it under its own version matches.
- Replay twice gives the same result and adds no event.

## Limits
- Replay shows that a decision reproduces from the stored data, not that it was right.
- It rebuilds from the evidence as it is now: a status change after the decision (a later rejection) shows as a difference even though nothing was tampered with.
- Model output is not replayed; no decision depends on it.
- The evaluation on two seeds is Issue #151.
