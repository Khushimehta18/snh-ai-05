# Phase 8 Completion Record

Verified 2026-12-06 against live GitHub state. This record is delivered by the PR that closes #176.

## Issues and deliverables
| Issue | State | Merged PR | Deliverable |
|---|---|---|---|
| #165 Outcome and attribution data model | closed, completed | #177 | migration `0007_outcome_attribution.sql`, typed records, Phase 8 Issues in the manifest and roadmap |
| #166 Audit stages for outcome, attribution, recalibration | closed, completed | #178 | migration `0008_audit_stages.sql` (table rebuild, chain verified on a populated database), event builders |
| #167 Outcome ingestion and correctness rule | closed, completed | #179 | `outcome_rules_v1.json`, `feedback/outcomes.py`, outcome and pending API |
| #168 Recalibration from outcomes | closed, completed | #180 | `feedback/recalibrate.py`, one observation per decision, versioned calibrator |
| #169 Error attribution engine | closed, completed | #181 | `feedback/attribute.py`, `attribution-v1` |
| #170 Attribution persistence and API | closed, completed | #182 | attribution in the ingestion transaction, attribution and summary endpoints |
| #171 Simulated outcomes and planted causes | closed, completed | #183 | `feedback/simulate.py` |
| #172 Feedback metrics | closed, completed | #184 | `feedback/metrics.py` |
| #173 Safeguards | closed, completed | #185 | `test_feedback_safeguards.py`, `docs/feedback/safeguards.md` |
| #174 Evaluation | closed, completed | #186 | `scripts/evaluate_feedback.py`, `docs/testing/feedback-evaluation.md` |
| #175 Documentation | closed, completed | #187 | README sections, `docs/testing/feedback-tests.md` |
| #176 Record Phase 8 completion | closed by the PR that adds this file | this PR | this file |

## Verification
- `ci` and `phase-gate` passed on every PR listed (the #165 merge waited for a pending gate and was merged by hand once it passed). All PRs were merged by merge commit and the `protect-main` ruleset (deletion, non_fast_forward, pull_request, required_status_checks) was unchanged after each merge. Every PR passed `./scripts/check.sh` before it was pushed.
- Tests (measured, `./scripts/check.sh`, Python 3.14.8, Linux): 17 gate tests, 470 backend tests (95 in the feedback files plus 4 audit-stage tests) and 4 frontend tests passed; ruff, mypy, frontend lint and build reported no problems. Per-file counts are in `docs/testing/feedback-tests.md`.
- End to end on a real uvicorn server with a temporary database (recorded in `docs/feedback/api.md`): S5 approved, a defaulted outcome attributed to `policy_rule_error` without corrections and to `evidence_wrong_or_stale` with the true income; chain verified.
- The gate script's predecessor check was run against the live API for a hypothetical Phase 9 PR with Phase 8 treated as complete in memory: the only error was that #176 was not yet closed, as expected before this PR merges.

## What exists now
Append-only outcomes (corrections are new rows), a versioned correctness rule, one-observation-per-decision recalibration with a new calibrator version, attribution of wrong decisions to one of seven causes by replaying the decision with corrected inputs, audit events for outcome, recalibration and attribution, a pending count excluded from metrics, and a summary API. No rule threshold or model is changed automatically.

## Measured results (SIMULATED outcomes, two seeds of 305 applications; details in `docs/testing/feedback-evaluation.md`; rerun identical)
- 275 decisions with an outcome and 30 pending (excluded) per seed. Decision accuracy 249 of 275 (91%) and 257 of 275 (93%) against a simulated ceiling of about 0.90 set by the 10 percent flip.
- Held-out Brier before recalibration 0.433 and 0.417, after 0.080 and 0.071, constant base rate 0.080 and 0.061. Recalibration fixed miscalibration and did not beat the base rate on one seed; resolution 0.011 and 0.001. Flagged noisy.
- Attribution on planted wrong decisions: 18 of 18 visible cases per seed (4 of 18 for always naming the most common cause), 0 of 4 blind cases.

## Deviations from the Issue text and plan
- `calibration_error` and `model_judgment` are secondary-only causes, because the decision never reads a model and confidence cannot flip a verdict (documented in `docs/feedback/attribution.md`).
- An accuracy baseline "always the more common verdict" was added in #172 and #174 and removed in #175: it equalled the accuracy and was not a baseline.
- REFER counts as right only when the human reviewer rejects, per the contributor's choice.
- Migration 0008 rebuilds `audit_event` because SQLite cannot alter a CHECK.

## Open items and untested
- **All outcomes are simulated. Nothing here shows real calibration, real defaults or real reviewer behavior, and no fairness claim is made.** The outcome rules, attribution method and all earlier thresholds are proposals pending the contributor's review.
- The corrections that drive attribution are simulated ground truth that nobody supplies in real life; without them S5 is attributed to `policy_rule_error`.
- The audit chain does not cover the outcome table: an edited outcome row is not detected (asserted by a test). Not tested: concurrent writers, authentication, large volumes, real reviewers.
- No UI (Phase 9), no FR8, no model weight updates.

## Next
Phase 9 (Frontend) may start after this PR is merged and the live gate check passes. It was not started.
