# Feedback Data Model

Added in Issue #165 (migration `0007_outcome_attribution.sql`, `backend/app/feedback/models.py`). Requirements FR15 to FR17 (`docs/feasibility/requirements.md`); design in `docs/research/feedback-and-learning.md`. Boundaries: no UI (Phase 9), no automatic model update, no FR8, no fairness claim. Every outcome in this project is synthetic.

## Tables (both append-only: triggers block update and delete)
| Table | Holds |
|---|---|
| `outcome` | decision id, observed result (`repaid`, `defaulted`, `reviewer_approve`, `reviewer_reject`), reporter (`human`, `code`, `simulated`), a short source note (at most 200 characters), the `simulated` flag, the reported time |
| `error_attribution` | decision id, outcome id (unique: one attribution per outcome), primary cause, optional different secondary cause, method version, evidence JSON object |

Causes (FR17): `evidence_missing`, `evidence_wrong_or_stale`, `conflict_undetected`, `policy_rule_error`, `model_judgment`, `calibration_error`, `outcome_unreliable`.

## Rules
- A later outcome, or a correction, is a new row for the same decision; the newest row wins and earlier rows stay. A decision with no outcome row is pending and is excluded from metrics (the count is reported, Issue #167).
- A `simulated` reporter requires `simulated = 1` (CHECK and model validator).
- For a REFER decision the observed result is the human reviewer's final call (`reviewer_approve` or `reviewer_reject`); what counts as correct is decided in Issue #167.
- The source note is untrusted text. No rule and no model reads it, and it is never written to the audit trail (ids and hashes only).

## Not here
Ingestion, correctness, recalibration, attribution logic and API are later Phase 8 Issues (#166 to #170). The audit trail stages for these records need migration `0008` (#166), because the stage list of `audit_event` is a CHECK.
