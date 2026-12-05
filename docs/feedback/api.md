# Feedback API

Added in Issues #167 and #170. All outcomes are synthetic and `simulated` defaults to true. No UI. Correctness rules are in `outcomes.md`, the counting in `recalibration.md`, the causes in `attribution.md`.

| Endpoint | Returns |
|---|---|
| `POST /decisions/{id}/outcome` | the stored outcome, the decision label, whether it was right, the outcome it replaces, the bucket recalibration it caused, the attribution when the decision was wrong, and the history |
| `GET /decisions/{id}/outcome` | the newest outcome with its history and attribution; 404 `pending` if none |
| `GET /decisions/{id}/attribution` | the attribution of the newest outcome; 404 `pending` (no outcome), 404 `no_attribution` (the newest outcome says it was right) |
| `GET /feedback/pending` | count and ids of decisions with no outcome |
| `GET /feedback/summary` | decisions, decisions with an outcome, pending count, right and wrong per label, counts per primary and secondary cause, all over the newest outcome of each decision |

`corrections` in the POST body is optional simulated ground truth: `true_income`, `true_documents` (document type, optional income and date) and `outcome_unreliable`. It is validated (numbers and ids only), never read from the note, and only its hash is audited. With no corrections the stored facts are taken as true.

On one POST the outcome row, the recalibration state, the attribution and their audit events (`outcome`, `recalibration` when the bucket changed, `attribution` when wrong) are written in one transaction; a failure leaves none of them (tested), and the anchor is refreshed after the commit. A correction creates new rows; an old attribution stays as history and `GET .../attribution` follows the newest outcome.

## Run against a real server (uvicorn, temporary database, port 8768, 2026-12-06, measured)
S5 (income 60000 stated and documented, true income 40000) was decided APPROVE with no finding. A `defaulted` outcome with no corrections was attributed to `policy_rule_error` (stored facts taken as true) and recalibrated bucket `APPROVE:...` to version `beta-bernoulli-v1+r1`. The same outcome with the true income and documents was attributed to `evidence_wrong_or_stale` (the corrected replay decides REJECT). `/feedback/summary` showed one APPROVE wrong and one `evidence_wrong_or_stale`; `/audit/verify` was ok at sequence 11.

## Limits
No authentication; concurrent writers not tested; corrections are simulated ground truth; the summary walks every outcome and is not built for large databases.
