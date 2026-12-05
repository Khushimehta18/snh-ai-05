# Phase 4 Completion Record

Verified 2026-12-05 against live GitHub state. This record is delivered by the PR that closes #87.

## Issues and deliverables
| Issue | State | Merged PR | Deliverable |
|---|---|---|---|
| #77 Evidence data model and migrations | closed, completed | #88 | migration `0002_evidence.sql`, typed records, PROV mapping, Phase 4 Issues in the manifest and roadmap |
| #78 Evidence repository and persistence | closed, completed | #89 | `backend/app/evidence/repository.py` |
| #79 Synthetic scenarios and data generator | closed, completed | #90 | `backend/app/evidence/generator.py`, stored fixture of 300 applications |
| #80 Application and evidence ingestion API | closed, completed | #91 | `POST /applications`, application and evidence reads, reliability proposal table, startup migrations |
| #81 Untrusted evidence handling | closed, completed | #92 | `untrusted.py`: delimiting and phrase-list flag |
| #82 Verification and reliability metadata | closed, completed | #93 | `verify.py`, `POST /applications/{id}/verify`, reliability in reads |
| #83 LLM-assisted field extraction | closed, completed | #94 | `extract.py`, prompt `extract-evidence-v1`, recorded answers |
| #84 Evidence graph relationships and read API | closed, completed | #95 | edge and graph endpoints |
| #85 Evaluation on the synthetic set | closed, completed | #96 | `scripts/evaluate_evidence.py`, `docs/testing/evidence-evaluation.md` |
| #86 Evidence engine documentation | closed, completed | #97 | diagram, README sections, test notes |
| #87 Record Phase 4 completion | closed by the PR that adds this file | this PR | this file |

## Verification
- `ci` and `phase-gate` passed on every PR listed. All PRs were merged by merge commit, and the `protect-main` ruleset (deletion, non_fast_forward, pull_request, required_status_checks) was unchanged after each merge. No commit has a co-author trailer, and no secret was committed (the key lives only in the git-ignored `.env`).
- Tests (measured, `./scripts/check.sh`, Python 3.14.8, Node v26.12.0): 17 gate tests, 115 backend tests and 4 frontend tests passed; ruff, mypy, frontend lint and build reported no problems. Per-file counts and gaps are in `docs/testing/evidence-engine-tests.md`.
- End to end on a real uvicorn server with a temporary database: submit (201), verify (all verified), store a `contradicts` edge (201), the same edge again (409), read the graph (200).
- The gate script's predecessor check was run against the live API for a hypothetical Phase 5 PR with Phase 4 treated as complete in memory; its only error was #87 not yet closed, which this PR closes. Phases 0 to 3 and Issues #77 to #86 verified. `ci` on `main` succeeded at commit 69f3fd2, the last merge before this PR.

## What exists now
- Evidence tables (append-only), repository, ingestion, verification, untrusted-text handling, model extraction as interpretations, edges and a graph read endpoint, all on synthetic data.
- A seeded generator with planted labels and a reproducible evaluation (`--live` re-records from Gemini, the default replays recorded answers).

## Measured results (synthetic data, details and limits in `docs/testing/evidence-evaluation.md`)
- Phrase-list injection flag: 33 of 33 and 30 of 30 plain injections caught (by construction), 0 of 26 and 0 of 38 reworded injections caught, 0 false alarms, for seeds 20261205 and 7.
- Ingestion: 0 failures and 0 verification rejections over 1,749 documents; planted conflicts, stale and missing documents are valid evidence for Phase 6 to find.
- Extraction with `gemini-3.5-flash-lite` on 60 sampled documents (live, 2026-12-05): all three fields right in 54, income and period right in all 60, 0 failed calls after retries. The 6 misses were the correct employer with a trailing full stop. The model reported instructions in all 36 injected documents and none of the 24 clean ones. A regex written for the generator's templates scored 60 of 60, so the synthetic text is easy and the numbers do not predict real documents.

## Deviations from the Issue text
- #78: an exact duplicate cannot be linked by an edge when only one row is stored; the existing id is returned with `created: false`.
- #80: the source reliability proposal table was added here, not in #82, because a source row requires a reliability.
- #83: no endpoint triggers extraction; it is a module used by the evaluation.

## Open items and untested
- Reliability values (payslip 0.7, bank statement 0.9, identity document 0.9, other 0.5) are proposals by judgment, not measured.
- The injection flag is not a defence; extraction was not evaluated against attacks other than the two sentences used.
- Samples are small (9 to 12 documents per row); the live run is one time of day on one model; free-tier limits can change.
- Concurrency, large submissions and database growth were not tested. The evidence endpoints have no authentication.
- No conflict, staleness or missing-document detection (Phase 6), decision logic, confidence, audit chain, feedback or attribution; fairness is not evaluated and no fairness claim is made.
- The frontend still shows only the health status. The contributor's screenshot showed that page rendering in a browser.

## Next
Phase 5 (Decision Engine) may start after this PR is merged and the live gate check passes. Phase 5 has no Issues yet and was not started.
