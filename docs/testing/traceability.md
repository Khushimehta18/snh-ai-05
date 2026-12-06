# Requirements traceability and test gaps

Issue #212 (Phase 10). Requirements: `docs/feasibility/requirements.md`. Counts measured on 2026-12-06 (Windows 11, Python 3.14, Node 24.19.0): 517 backend tests in 51 files, 23 gate and scanner tests in `tests/`, 35 frontend tests plus 10 end-to-end tests that need a live server. All passed. "Tests" means the file contains tests for the requirement; it does not mean the requirement is fully proven (see Limits).

## Functional requirements
| ID | Test files (backend/tests unless noted) | Status |
|---|---|---|
| FR1 accept application and documents | `test_ingestion_api`, `test_api_validation`, `test_evidence_repository`, `test_decision_input` | tested |
| FR2 versioned rules, each result stored | `test_policy`, `test_rules_v2`, `test_decision_pipeline`, `test_decision_model`, `test_audit_replay` | tested |
| FR3 APPROVE, REJECT, REFER; REFER on conflict or missing evidence | `test_decision_pipeline`, `test_decision_api`, `test_rules_v2`, `test_decision_safeguards`, `test_scenarios_integration` | tested |
| FR4 raw, verified, rejected evidence with hash, source, timestamps | `test_evidence_model`, `test_evidence_repository`, `test_verify`, `test_ingestion_api` | tested |
| FR5 edges: supports, contradicts, duplicates, derived from | `test_evidence_model`, `test_graph_api`, `test_conflicts`, `test_stale_duplicates`, `test_scenarios_integration` | tested |
| FR6 evidence text is untrusted data | `test_untrusted`, `test_injection_regression`, `test_decision_safeguards`, `test_ingestion_api`, `test_extract`; frontend `EvidenceGraph.test.tsx`, `security.test.ts` | tested; flag misses reworded text (`docs/security/injection-regression.md`) |
| FR7 deterministic detection of inconsistency, stale, duplicate, missing | `test_conflicts`, `test_stale_duplicates`, `test_findings_model`, `test_decision_input` | tested |
| FR8 model-judged contradiction | none | **not implemented**, deferred by decision; nothing to test |
| FR9 evidence and decision confidence from components | `test_evidence_confidence`, `test_confidence_api`, `test_confidence_safeguards` | tested |
| FR10 per-bucket Beta-Bernoulli recalibration, versioned | `test_calibrator`, `test_feedback_recalibration` | tested |
| FR11 Brier, reliability table, ECE, noisy flag, labelled simulated | `test_calibration_metrics`, `test_feedback_metrics`, `test_feedback_evaluation` | tested; labels checked by reading `docs/testing/*-evaluation.md`, not by a test |
| FR12 append-only stage records, versions, chained hashes | `test_audit_chain`, `test_audit_stages`, `test_audit_model`, `test_audit_anchor`, `test_audit_concurrency`, `test_audit_feedback_stages`, `test_audit_safeguards` | tested |
| FR13 JSON export of one decision's trace | `test_audit_api`, `test_audit_replay`, `test_scenarios_integration` | tested |
| FR14 reads of the trail logged | `test_audit_api` | tested |
| FR15 outcomes append-only, reporter stored, pending excluded and counted | `test_feedback_outcomes`, `test_feedback_api`, `test_feedback_model`, `test_feedback_metrics` | tested |
| FR16 attribution by replay with corrected inputs | `test_feedback_attribution`, `test_feedback_api`, `test_audit_feedback_stages`, `test_scenarios_integration` | tested on simulated ground truth |
| FR17 seven attribution categories | `test_feedback_attribution`, `test_feedback_model` | tested |
| FR18 LLM output validated, invalid rejected and logged, provider, model, prompt version recorded | `test_llm`, `test_extract`, `test_decision_explain`, `test_audit_model` | tested with recorded and fake providers; the live Gemini provider is not exercised in CI |

## Non-functional requirements
| ID | Evidence | Status |
|---|---|---|
| NFR1 runs locally, provider by environment variable, recorded provider needs no key | `test_llm`, `test_app`; every test runs without a key | tested; live Gemini last run in earlier phases, not re-run |
| NFR2 no secrets in the repository | `tests/test_scan_secrets.py`, `test_secret_handling`, CI secrets scan | tested |
| NFR3 deterministic stages reproducible | `test_audit_replay` (every core scenario replays exactly under both rules versions), `test_decision_pipeline`; evaluation scripts rerun identical | tested |
| NFR4 typed code, validated inputs, explicit errors | ruff and mypy in CI (tools, no test file); `test_api_validation`, `test_app` for the error shape | partly tested; "no duplicated logic" is not measured |
| NFR5 unit tests for every deterministic stage; metrics state their basis | per-stage files above; labelling checked by reading docs | tested for stages; labelling is manual |
| NFR6 one decision in a few seconds | `scripts/measure_latency.py`, below | measured |

## NFR6: measured latency
Method: real `uvicorn` on one worker, temporary SQLite file, recorded provider (no model call on this path), the Python client `scripts/measure_latency.py` on the same laptop (13th Gen Intel Core i5-13420H, 12 logical processors, 15.6 GB RAM, Windows 11, Python 3.14). Each run submits S1 to S5 in turn, verifies and decides.

| Runs | Step | Median | p95 | Max |
|---|---|---|---|---|
| 200 | submit | 18.7 ms | 24.1 ms | 98.5 ms |
| 200 | verify | 29.5 ms | 35.4 ms | 99.7 ms |
| 200 | decision | 48.8 ms | 56.4 ms | 180.6 ms |
| 200 | total | 97.6 ms | 113.1 ms | 229.3 ms |

A first run of 50 gave a total median of 104.1 ms and p95 of 119.5 ms. A decision with a live model for the explanation would add the provider's latency (spikes in `docs/feasibility/spike-results.md` saw errors and one hang); that path was not measured here. The database held at most 200 applications.

## Gaps found and what was done
- No test ran S1 to S5 through the API in one process against the expected records in `requirements.md` (S1 high confidence without conflicts, S2 contradicts edge and finding, S3 missing list and lower confidence, S4 flagged data with unchanged decision, S5 outcome, attribution and a new calibrator version). Added `test_scenarios_integration.py` (6 tests).
- NFR6 had no measurement. Added `scripts/measure_latency.py` and the table above.
- FR8 is open by decision, not a gap in tests.

## Limits
File-level mapping does not prove each requirement is fully covered: a file can test only part of one. There is no line or branch coverage measurement (no coverage tool is installed; adding one would be a new dependency). All outcomes and calibration are simulated. The frontend is tested in jsdom, not in a real browser. Not tested at all: several processes, large databases, a live model in CI, and the Vite proxy with a token.
