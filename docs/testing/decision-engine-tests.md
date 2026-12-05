# Decision Engine Tests

Run on 2026-12-06 with `./scripts/check.sh` (Python 3.14.8, Node v26.12.0, Linux). Result: 17 gate tests, 183 backend tests and 4 frontend tests passed; ruff, mypy, frontend lint and build reported no problems (measured). No test uses the network or a key.

| Backend test file | Tests | What it covers |
|---|---|---|
| `test_decision_model.py` | 9 | decision schema constraints, foreign keys, one result per rule, history, append-only triggers, typed records |
| `test_policy.py` | 10 | config validation failures, thresholds read from the file, each rule below, at and above its threshold, result order, rule kinds |
| `test_decision_input.py` | 9 | verified evidence used, raw and rejected excluded, missing list, no free text in the input, snapshot, 125 synthetic applications |
| `test_decision_pipeline.py` | 10 | each label, precedence, abstention with a stand-in rule, determinism, a changed rules version, boundaries |
| `test_decision_api.py` | 10 | the endpoints over HTTP, history and latest, determinism, error shapes, stored rows, bad policy file stops startup |
| `test_decision_explain.py` | 12 | no evidence text in the prompt input, recorded answers, stored metadata, failures stored as errors with the decision unchanged, explanation never read by the rules |
| `test_decision_safeguards.py` | 8 | injected documents against clean twins on 300 applications, attacks on all three labels, missing evidence always REFER |

The decision evaluation on two synthetic seeds is in `decision-evaluation.md`, produced by `scripts/evaluate_decisions.py` (simulated; rerunning gave an identical report).

## Commands run for the docs
Every command in the README decision examples was run against uvicorn on a temporary database on 2026-12-06 (measured): submit, verify, decide (201 APPROVE, `all_rules_passed`), read the latest (200), read the history (one decision), an unknown application (404 `not_found`), and a payslip-only application (REFER, `missing_evidence`, missing `bank_statement, id_document`).

## Not covered
- Concurrent requests or writers, and a large number of decisions.
- Live Gemini behaviour in CI: the explanation answers were recorded by hand with `scripts/record_explanations.py` (3 calls) and replayed.
- Whether a drafted explanation is faithful to the decision beyond its schema; only the three recorded answers were read by hand.
- An API endpoint for explanations, which does not exist.
- Conflicts, stale documents, duplicates and confidence; those are Phase 6.
- Test counts change with every PR; this file records the Issue #107 run only.
