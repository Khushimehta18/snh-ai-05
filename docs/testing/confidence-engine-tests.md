# Confidence Engine Tests

Run on 2026-12-06 with `./scripts/check.sh` (Python 3.14.8, Node v26.12.0, Linux). Result: 17 gate tests, 285 backend tests and 4 frontend tests passed; ruff, mypy, frontend lint and build reported no problems (measured). No test uses the network or a key.

| Backend test file | Tests | What it covers |
|---|---|---|
| `test_findings_model.py` | 11 | finding and confidence schema constraints, uniqueness, append-only triggers, typed records |
| `test_conflicts.py` | 16 | income, employer and temporal detection, tolerance boundaries, idempotent storage, edges, fixture against planted labels |
| `test_stale_duplicates.py` | 12 | stale age boundary, duplicate content, combined detection |
| `test_rules_v2.py` | 14 | v2 config, rules chosen by config, S2 REFER under v2 and APPROVE under v1 on one input, precedence, determinism |
| `test_evidence_confidence.py` | 11 | config validation, each component, penalties, ranges, isolation from text |
| `test_calibrator.py` | 15 | config validation, posterior math (spike 4 values), buckets, counts, repository |
| `test_calibration_metrics.py` | 11 | Brier, reliability table, ECE, resolution, baseline, noisy flags, simulated outcomes |
| `test_confidence_api.py` | 5 | default rules version, S2 over HTTP, unknown version, one transaction and append-only, confidence ordering |
| `test_confidence_safeguards.py` | 7 | injected twins, text claims, interpretations, source check, S5 still undetected |

Phase 5 tests that asserted exact field lists or the default rules version were updated (`test_decision_input.py`, `test_policy.py`, `test_decision_api.py`); their assertions are otherwise unchanged and v1 behaviour is requested explicitly.

The confidence evaluation on two synthetic seeds is in `confidence-evaluation.md`, produced by `scripts/evaluate_confidence.py` (simulated; rerunning gave an identical report).

## Commands run for the docs
The README Phase 6 example was run against uvicorn on a temporary database on 2026-12-06 (measured): submit (201), verify, decide (REFER `unresolved_conflict`, rules-v2), findings (two high `income_mismatch`), decide with `rules-v1` (APPROVE), history (2 decisions), and an unknown version (422 `unknown_rules_version`).

## Not covered
- Concurrent requests or writers.
- Real outcomes: nothing is calibrated on real data, and outcome ingestion is Phase 8.
- Explanations for rules-v2 decisions (recordings exist for v1 text only).
- Duplicate documents and impossible dates in generated data (the generator plants none): unit tests only.
- S5 (consistent overstatement) and model-judged contradictions (FR8, deferred).
