# Decision Data Model

Added in Issue #99 (migration `backend/app/db/migrations/0003_decision.sql`, types in `backend/app/decision/models.py`). Requirements FR2 (each rule result is stored) and FR3 (APPROVE, REJECT or REFER). This is a design, not a measurement.

## Tables
| Table | Holds |
|---|---|
| `decision` | application, `label` (APPROVE, REJECT or REFER), `reason_code` and `reason`, `rules_version`, `as_of` date, `snapshot`, creation time |
| `rule_result` | one row per rule of a decision: rule id and version, outcome (`pass`, `fail`, `not_applicable`), the inputs the rule used, a plain explanation |

Both tables are append-only (triggers refuse UPDATE and DELETE). Running the pipeline again adds a new decision and keeps the earlier ones, so the latest row is the current decision and the rest is history. A rule appears once per decision.

## Snapshot
`snapshot` is JSON naming the evidence the decision used (id, document type, content hash) and the evidence it excluded with its status, plus the as-of date. Spike 5 in `docs/feasibility/spike-results.md` showed a later replay needs the input, the as-of date and the rules version; storing them with the decision lets Phase 8 replay it. The database only checks that the snapshot is valid JSON; its contents are defined by Issue #101.

## The label is REFER
The requirements and the project use `REFER` for "send to a human". The milestone text says NEEDS_REVIEW; the database refuses that value.

## Not in this Issue
Rules and thresholds (#100), input assembly (#101), the pipeline (#102), the API (#103) and explanations (#104). Conflict, stale and duplicate detection are Phase 6, so until then a decision does not look at them.
