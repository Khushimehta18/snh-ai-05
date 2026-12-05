# Outcome Ingestion

Added in Issue #167 (`backend/app/feedback/outcomes.py`, `outcome_rules_v1.json`, `backend/app/api/feedback.py`). FR15. Boundaries: all outcomes are synthetic and `simulated` defaults to true; no UI; no model reads outcome text; recalibration and attribution are Issues #168 to #170.

## Correctness rule (`outcome-rules-v1`, a proposal pending contributor review)
| Decision | Allowed results | Counts as right |
|---|---|---|
| APPROVE | `repaid`, `defaulted` | `repaid` |
| REJECT | `repaid`, `defaulted` | `defaulted` (the applicant would have defaulted) |
| REFER | `reviewer_approve`, `reviewer_reject` | `reviewer_reject` (the referral found a real problem) |

- A REJECT result is counterfactual: a rejected loan is never repaid or defaulted for real. It is accepted only when `simulated` is true; otherwise 409 `counterfactual_outcome`.
- A REFER reviewer approval means the referral was needless (an override), which counts as wrong. This is a judgment, not measured, and a reviewer can be wrong; `outcome_unreliable` is an attribution cause for that (Issue #169).
- A result a label cannot have (for example `repaid` on a REFER) is 409 `impossible_outcome`.
- `correctness(label, observed, rules)` is a pure function. Deviation from the Issue text: it takes no separate "truth" argument, because for a REFER the reviewer's recorded call is the observed result.

## API
| Endpoint | Behaviour |
|---|---|
| `POST /decisions/{id}/outcome` | body `observed`, optional `reported_by` (default `human`), `simulated` (default true), `source_note` (at most 200 characters), `reported_at`; returns the stored outcome, the decision label, whether it was right, the outcome it replaces and the history. 404 unknown decision, 409 impossible or counterfactual, 422 invalid body |
| `GET /decisions/{id}/outcome` | the newest outcome with its history; 404 `pending` if none |
| `GET /feedback/pending` | count and ids of decisions with no outcome (they are excluded from every outcome metric) |

A later report or correction is a new row; the newest wins and earlier rows stay. The outcome row and its `outcome` audit event are written in one transaction, and the anchor is refreshed after the commit. The note is untrusted text: it is stored, only its SHA-256 goes into the audit event, and no rule or model reads it.

## Run against a real server (uvicorn, temporary database, 2026-12-06, measured)
S2 decided REFER; pending count 1; a `reviewer_reject` outcome returned `correct: true` and `simulated: true`; `repaid` on the same REFER returned 409 `impossible_outcome`; pending count 0; `/audit/verify` ok with anchor sequence 7.

## Limits
- The rule is a proposal. No real lender, no real outcome.
- Concurrent writers are not tested. No authentication.
