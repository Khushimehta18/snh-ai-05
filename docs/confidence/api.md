# Confidence in the Decision API

Added in Issue #125 (`backend/app/decision/run.py`, `backend/app/api/decisions.py`).

## Behaviour
- `POST /applications/{id}/decision` accepts `as_of` and `rules_version` (`rules-v1` or `rules-v2`; default `rules-v2`; an unknown value gives 422 `unknown_rules_version`). Both packaged versions are loaded at startup. `POLICY_CONFIG_PATH` replaces its version and becomes the default; `CONFIDENCE_CONFIG_PATH` and `CALIBRATOR_CONFIG_PATH` override the confidence files. A bad file stops startup.
- One transaction stores the findings (and their edges), the decision with its rule results and the confidence record. A failure leaves none of them.
- Findings are detected with the v2 thresholds for every decision, so the confidence reflects conflicts even under `rules-v1`, which does not act on them.
- The response carries `confidence`: evidence confidence, decision confidence, the four components, bucket, formula and calibrator versions, prior and bucket counts, and `calibrated` (false while the bucket has no outcomes).
- `GET /applications/{id}/decision` returns the latest decision with its confidence; `GET /applications/{id}/findings` lists findings.

## Measured on a real server run (uvicorn, temporary database, as-of 2026-12-05)
| Case | Label | Reason | Evidence conf. | Decision conf. |
|---|---|---|---|---|
| S1, default v2 | APPROVE | all_rules_passed | 0.556 | 0.556 (uncalibrated) |
| S2, default v2 | REFER | unresolved_conflict | 0.139 | 0.139 (uncalibrated) |
| S2, rules-v1 | APPROVE | all_rules_passed | 0.139 | 0.139 |
| S3, default v2 | REFER | missing_evidence | 0.296 | 0.296 (uncalibrated) |

Decision confidence equals evidence confidence because no outcomes exist yet (Phase 8).

## Limits
Phase 5 clients that sent no `rules_version` now get `rules-v2`; request `rules-v1` to replay the Phase 5 behaviour. The confidence of a rules-v1 decision is computed too, but v1 does not act on the findings.
