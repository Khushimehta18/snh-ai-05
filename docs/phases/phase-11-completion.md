# Phase 11 Completion Record

Verified 2026-12-08 against live GitHub state. This record is delivered by the PR that closes #231. It records that the submission materials in the repository are ready. **It does not mean the project has been submitted: the demo video has not been recorded and the form has not been filled in.**

## Issues and deliverables
| Issue | State | Merged PR | Deliverable |
|---|---|---|---|
| #225 Real browser check and screenshots | closed, completed | #232 | `scripts/browser_check.py`, `docs/submission/browser-check.md`, screenshots |
| #226 API reference and schema | closed, completed | #233 | `scripts/gen_reference.py`, `api-reference.md`, `database-schema.md`, drift tests |
| #227 Final README and install guide | closed, completed | #234 | `README.md`, `docs/PROJECT_OVERVIEW.md` |
| #228 Demo script | closed, completed | #235 | `docs/submission/demo-script.md` |
| #229 Presentation | closed, completed | #236 | `docs/submission/TrustChain-AI.pptx`, `scripts/build_deck.py` |
| #230 Submission details | closed, completed | #237 | `docs/submission/submission-details.md` |
| #238 Audit anchor under parallel requests (bug) | closed, completed | #239 | process lock, regression test |
| #231 Record Phase 11 completion | closed by the PR that adds this file | this PR | this file |

## Verification
- `ci` and `phase-gate` passed on each PR before it was merged by merge commit.
- Fresh clone, Windows 11, Python 3.14, Node 24.19.0, npm 11.17.0: documented install, both servers and the demo seed worked; secrets scan 0 findings, 23 gate tests, ruff and mypy clean, 520 backend tests, frontend lint and build clean, 35 frontend tests passed and 10 end-to-end tests skipped. After the fix in #239 the same clone passed 521 backend tests.
- After #239, on `main` with a real server: the 10 end-to-end tests passed and `/audit/verify` was ok at 47 events with a matching anchor.
- Browser: Microsoft Edge 158, S1 to S5 rendered all four sections with no content security policy violation (measured in #225).
- `scripts/check.sh` was not run on this machine (it expects Unix venv paths); its steps were run one by one.

## Found in this phase
- **Parallel requests could lose an audit anchor update** (#238), so an untouched chain failed verification. A test run on merged `main` showed it once. Fixed and tested within one process.
- The demo seed script added an edge by hand that the system creates itself (#232).
- The README had a wrong default for `POLICY_CONFIG_PATH` and statements that were no longer true (#234).
- Before this phase began, four commits (`feefe65`, `9cb70b6`, `1c31239`, `2b09d17`) were pushed to `main` without a pull request, including the frontend redesign. The checks were run on `main` afterwards and passed.

## Not done: only the contributor can do these
See the checklist in `docs/submission/submission-details.md`.
- Record the demo video (at most 5 minutes); the timing has not been rehearsed.
- Review the slides and apply a hackathon template if one is required.
- Fill in and submit the form before the deadline (8 December 2026; the time of day is not recorded).
- Decide about a `LICENSE` file; the public repository has none.

## Open items and untested
- No API route calls a language model; extraction and explanation are library steps.
- All data is synthetic and all outcomes simulated; no accuracy or fairness claim. Thresholds remain proposals pending review.
- The API is open by default; no TLS, users or roles; the web view cannot send the token.
- Several processes sharing one database or anchor are not tested. A verification between another request's commit and anchor write can report `anchor_behind` for a moment.
- Not tested: Linux or macOS install by hand, other browsers, mobile widths, accessibility, load, a live Gemini run in this phase.
- FR8 (model-judged contradictions) remains deferred.
