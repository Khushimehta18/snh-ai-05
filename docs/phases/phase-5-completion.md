# Phase 5 Completion Record

Verified 2026-12-06 against live GitHub state. This record is delivered by the PR that closes #108.

## Issues and deliverables
| Issue | State | Merged PR | Deliverable |
|---|---|---|---|
| #99 Decision data model and migration | closed, completed | #109 | migration `0003_decision.sql`, typed records, Phase 5 Issues in the manifest and roadmap |
| #100 Policy rule registry and versioned configuration | closed, completed | #110 | `backend/app/policy/`, `rules_v1.json` (proposed thresholds) |
| #101 Decision input assembly and missing-information detection | closed, completed | #111 | `decision/inputs.py`, snapshot, `evidence/seed.py` helper |
| #102 Decision pipeline core | closed, completed | #112 | `decision/pipeline.py` |
| #103 Decision persistence and API | closed, completed | #113 | `decision/repository.py`, `POST` and `GET` decision endpoints, `POLICY_CONFIG_PATH` |
| #104 Explanation drafting by the LLM | closed, completed | #115 | `decision/explain.py`, migration `0004`, prompt `explain-decision-v1`, 3 recorded answers |
| #105 Decision safeguards: injection and abstention tests | closed, completed | #114 | `test_decision_safeguards.py`, `docs/decision/safeguards.md` |
| #106 Evaluate decisions on the synthetic set | closed, completed | #116 | `scripts/evaluate_decisions.py`, `docs/testing/decision-evaluation.md` |
| #107 Decision engine documentation | closed, completed | #117 | README sections, diagram, test notes |
| #108 Record Phase 5 completion | closed by the PR that adds this file | this PR | this file |

## Verification
- `ci` and `phase-gate` passed on every PR listed. All PRs were merged by merge commit, and the `protect-main` ruleset (deletion, non_fast_forward, pull_request, required_status_checks) was unchanged after each merge. No commit has a co-author trailer, and no secret was committed (the key lives only in the git-ignored `.env`). Two PRs (#112 and #114) first failed `ci` on a lint or type error I pushed without a clean `check.sh`; a follow-up commit fixed each before merge.
- Tests (measured, `./scripts/check.sh`, Python 3.14.8, Node v26.12.0): 17 gate tests, 183 backend tests and 4 frontend tests passed; ruff, mypy, frontend lint and build reported no problems. Per-file counts and gaps are in `docs/testing/decision-engine-tests.md`.
- End to end on a real uvicorn server with a temporary database: S1 gave APPROVE, S3 gave REFER (`missing_evidence`), S1 with a 50000 request gave REJECT (`hard_rule_failed`), a payslip-only application gave REFER, an unknown application gave 404.
- The gate script's predecessor check was run against the live API for a hypothetical Phase 6 PR with Phase 5 treated as complete in memory. Its only error was #108 not yet closed, which this PR closes. Phases 0 to 4 and Issues #99 to #107 verified (one earlier attempt hit a dropped connection on #85 and was rerun). `ci` on `main` succeeded at commit 14e34e6, the last merge before this PR.

## What exists now
- Decision tables (append-only) with a replay snapshot, versioned policy configuration and three rules, input assembly from verified evidence, a pure pipeline with fixed precedence, an API to run and read decisions, and an LLM-drafted explanation stored apart from the decision. All on synthetic data.
- Decisions use only the stated income, the requested amount and the document checklist. No model takes part in the decision.

## Measured results (simulated, synthetic data; details and limits in `docs/testing/decision-evaluation.md`)
- Agreement with an independent calculation: 310 of 310 on both seeds (20261205 and 7), 0 pipeline failures, against majority-class baselines of 55% and 52%. REFER rate 13% and 14%. This checks the wiring: both sides use the same proposed thresholds.
- All 40 and 43 planted missing documents were referred with exactly the planted missing list. No decision differed between two identical runs (0 of 310 per seed).
- Safeguards: injected documents and clean twins gave identical decisions across the 300-application fixture set; plain and reworded injections changed no label for APPROVE, REJECT or REFER.
- Explanations: 3 live calls to `gemini-3.5-flash-lite` recorded (S1, S2 and S4 share one decision text); the answers were read by hand and match the facts.

## The limitation that remains
Conflicts between documents and the stated income, stale documents and duplicates are Phase 6. Until then a case like S2 (bank income far below stated income) is approved, and its explanation says all rules passed. In the simulated evaluation 97 of 172 and 100 of 161 approvals carried a planted conflict, stale document or employer mismatch. This phase makes no claim that approvals are sound and says nothing about lending accuracy.

## Deviations from the Issue text
- The label is REFER, as in the requirements, not NEEDS_REVIEW as in the milestone text.
- #101 gained a native blocked-by link on #100 because the checklist lives in the policy config.
- #104: the explanation has no API endpoint; it is a module and a table. A failure is stored as an error row, as the Issue scope says (the acceptance criteria say rejected and logged; both happen).
- #105: the check that a failed explanation leaves the decision unchanged is in #104's tests, because the explanation did not exist when #105 was built.

## Open items and untested
- **The thresholds (loan to income 0.5, minimum income 30000, three required documents) are proposals by judgment, not measured and not from any lender. The contributor has not reviewed them.** `rules_v1.json` carries that status; change it only with a new rules version.
- Explanation faithfulness was checked by hand on three texts, not evaluated. Only one model and one time of day were used.
- Concurrency, many decisions and database growth were not tested. The decision endpoints have no authentication.
- No confidence, calibration, audit chain, feedback or attribution; fairness is not evaluated and no fairness claim is made.
- The frontend still shows only the health status.

## Next
Phase 6 (Confidence) may start after this PR is merged and the live gate check passes. Phase 6 has no Issues yet and was not started.
