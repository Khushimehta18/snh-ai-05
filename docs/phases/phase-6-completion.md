# Phase 6 Completion Record

Verified 2026-12-06 against live GitHub state. This record is delivered by the PR that closes #130.

## Issues and deliverables
| Issue | State | Merged PR | Deliverable |
|---|---|---|---|
| #119 Conflict and confidence data model and migration | closed, completed | #131 | migration `0005_findings_confidence.sql`, typed records, Phase 6 Issues in the manifest and roadmap |
| #120 Deterministic conflict detection | closed, completed | #132 | `findings/detect.py` (income, employer, temporal), idempotent findings and edges |
| #121 Stale and duplicate evidence detection | closed, completed | #133 | stale and duplicate detectors, `detect_all` |
| #122 Decision integration and rules-v2 | closed, completed | #134 | `rules_v2.json`, `document_freshness` and `income_consistency` rules, `decision/prepare.py`, new precedence |
| #123 Evidence confidence components | closed, completed | #135 | `confidence/evidence.py`, `confidence_v1.json` |
| #124 Decision confidence and Beta-Bernoulli calibrator | closed, completed | #136 | `confidence/calibrator.py`, `calibrator_v1.json`, append-only calibrator state |
| #125 Confidence persistence and API | closed, completed | #137 | `decision/run.py`, `rules_version` in the request, `confidence` in the response, `GET .../findings` |
| #126 Calibration metrics | closed, completed | #138 | `confidence/metrics.py`, simulated outcomes labelled as such |
| #127 Safeguards | closed, completed | #139 | `test_confidence_safeguards.py`, `docs/confidence/safeguards.md` |
| #128 Evaluation | closed, completed | #140 | `scripts/evaluate_confidence.py`, `docs/testing/confidence-evaluation.md` |
| #129 Documentation | closed, completed | #141 | README sections, flow diagram, detector table, test notes |
| #130 Record Phase 6 completion | closed by the PR that adds this file | this PR | this file |

## Verification
- `ci` and `phase-gate` passed on every PR listed. All PRs were merged by merge commit, and the `protect-main` ruleset (deletion, non_fast_forward, pull_request, required_status_checks) was unchanged after each merge. No commit has a co-author trailer, and no secret was committed. Every PR in this phase passed `./scripts/check.sh` before it was pushed.
- Tests (measured, `./scripts/check.sh`, Python 3.14.8, Node v26.12.0): 17 gate tests, 285 backend tests (102 added in this phase) and 4 frontend tests passed; ruff, mypy, frontend lint and build reported no problems. Per-file counts and gaps are in `docs/testing/confidence-engine-tests.md`. `ci` succeeded on `main` at commit bab8e24, the last merge before this PR.
- End to end on a real uvicorn server with a temporary database: S1 APPROVE (evidence confidence 0.556), S2 REFER `unresolved_conflict` with two high `income_mismatch` findings and a `contradicts` edge (0.139), S2 with `rules-v1` APPROVE, S3 REFER `missing_evidence`, an unknown rules version 422.
- The gate script's predecessor check was run against the live API for a hypothetical Phase 7 PR with Phase 6 treated as complete in memory. Its only error was #130 not yet closed, which this PR closes.

## What exists now
- Deterministic detection of income conflicts, employer mismatches, impossible dates, stale and duplicate documents, stored as append-only findings with graph edges; `rules-v2`, which refers on a stale required document or an unresolved high-impact conflict while `rules-v1` stays selectable and replayable.
- Evidence confidence from four visible components, decision confidence from a per-bucket Beta-Bernoulli calibrator, both stored with the decision in one transaction and returned by the API; calibration metrics and an evaluation on simulated outcomes.
- Findings and confidence read no free text and no model output (tested).

## Measured results (simulated, synthetic data, two seeds of 310 applications; details and limits in `docs/testing/confidence-evaluation.md`)
- Detection: income conflicts 66 of 66 and 65 of 65 found; stale documents 108 of 108 and 137 of 137; employer mismatch 31 of 33 and 30 of 30; no false alarms. The two misses have fewer than two income documents.
- 91 of 172 and 93 of 161 Phase 5 approvals are now referred; no v2 approval carries a planted conflict or stale document.
- Confidence on simulated outcomes (fit on one half, report on the other, 155 forecasts each, flagged noisy): the calibrated decision confidence had a lower Brier score than the raw evidence confidence but not lower than the base-rate forecast, and its resolution was near zero. Confidence here says how much evidence supports a decision, not which decisions are right.

## Deviations from the Issue text
- The default rules version of the decision API is now `rules-v2`; Phase 5 clients get v2 unless they send `rules_version: "rules-v1"`. Five Phase 5 API and input tests were changed to request v1 or to allow the new fields; their assertions are otherwise unchanged.
- Findings are attached in `decision/prepare.py`, not in `assemble`, to avoid a circular import; `assemble` is unchanged.
- Findings use the v2 thresholds for every decision, so a v1 decision also carries findings and a confidence that reflects them.
- The employer mismatch, labelled `unseen` in the generator, is now looked for; it is a low-severity finding that lowers confidence and does not force REFER.
- Consistency skips stale findings because freshness already counts age.

## Open items and untested
- **The thresholds and weights are proposals by judgment, not measured and not from any lender: income tolerance 0.10, document age limit 90 days, conflict penalties 0.5 and 0.9, prior strength 4, band edges 0.5 and 0.8, noisy-sample size 200. The contributor has not reviewed them.** Each config file says so.
- S5 (income overstated consistently everywhere) is still approved with no finding, and no check here can find it. Duplicate documents and impossible dates are unit-tested only because the generator plants none. Model-judged contradictions (FR8) are deferred.
- Nothing is calibrated on real outcomes, because none exist; outcome ingestion and what counts as correct for a REFER decision are Phase 8. The evaluation outcomes are simulated and share assumptions with the generator.
- Explanations for v2 decisions were not recorded. Concurrency and large volumes were not tested. The decision endpoints have no authentication. Fairness is not evaluated and no fairness claim is made. The frontend still shows only the health status.

## Next
Phase 7 (Audit Trail) may start after this PR is merged and the live gate check passes. Phase 7 has no Issues yet and was not started.
