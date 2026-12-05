# Feedback Tests

Run on 2026-12-06 with `./scripts/check.sh` (Python 3.14.8, Linux). Result: 17 gate tests, 470 backend tests (95 added in this phase) and 4 frontend tests passed; ruff, mypy, frontend lint and build reported no problems (measured). No test uses the network or a key.

| Backend test file | Tests | What it covers |
|---|---|---|
| `test_feedback_model.py` | 9 | migration 0007 constraints, the seven causes, append-only, one attribution per outcome, typed records |
| `test_audit_feedback_stages.py` | 4 | migration 0008 table rebuild on a populated database (chain unchanged), triggers and stages, event builders |
| `test_feedback_outcomes.py` | 11 | outcome rules and their validation, correctness for every label and result, ingestion API, 404, 409, 422, pending, atomicity, anchor |
| `test_feedback_recalibration.py` | 12 | one observation per decision, corrections, repeats, versions, rollback, no config change, no text access |
| `test_feedback_attribution.py` | 15 | each cause, combined corrections, determinism, v1 replay, all seven causes reachable |
| `test_feedback_api.py` | 8 | S5 end to end, no attribution for a right decision, summary, atomic failure, hashes only in the event |
| `test_feedback_simulation.py` | 13 | oracle and outcome rule, seeded noise, corrections, planted cases (18 visible found, 4 blind missed) |
| `test_feedback_metrics.py` | 9 | accuracy, held-out split, hand-computed Brier, no leakage, attribution accuracy, pending exclusion |
| `test_feedback_safeguards.py` | 11 | no double counting, note and twin tests, source checks, config files unchanged, S5, stated limit, wording |
| `test_feedback_evaluation.py` | 3 | the evaluation script's invariants and a second identical run |

Other tests changed for this phase: `test_audit_*` and the decision tests were not changed; `test_feedback_recalibration.py` was updated once when `ingest_outcome` gained the policy arguments (assertions unchanged).

The evaluation over two seeds is in `feedback-evaluation.md`, produced by `scripts/evaluate_feedback.py` (SIMULATED; rerunning gave an identical report).

Not tested: concurrent writers, a crash during the migration 0008 rebuild (SQLite rolls the transaction back), real outcomes and reviewers, authentication, large volumes, a check that the outcome table matches the audit events.
