# Phase 7 Completion Record

Verified 2026-12-06 against live GitHub state. This record is delivered by the PR that closes #153.

## Issues and deliverables
| Issue | State | Merged PR | Deliverable |
|---|---|---|---|
| #143 Audit data model and migration | closed, completed | #154 | migration `0006_audit_event.sql`, typed records, Phase 7 Issues in the manifest and roadmap |
| #144 Hash chain core | closed, completed | #155 | `audit/chain.py` (canonical form, append, verify) |
| #145 External head anchor | closed, completed | #156 | `audit/anchor.py`, `AUDIT_HEAD_PATH` |
| #146 Stage and model-call recording | closed, completed | #157 | `audit/stages.py`, `audit/model_calls.py`, events written in the decision transaction |
| #147 Replay | closed, completed | #158 | `audit/replay.py` |
| #148 Audit API and export | closed, completed | #159 | `api/audit.py`, `audit-export-v1`, `get_decision` |
| #149 Read logging | closed, completed | #160 | `read` events, forward-only anchor fix |
| #150 Safeguards | closed, completed | #161 | `test_audit_safeguards.py`, `verify_events`, `docs/audit/safeguards.md` |
| #151 Evaluation | closed, completed | #162 | `scripts/evaluate_audit.py`, `docs/testing/audit-evaluation.md` |
| #152 Documentation | closed, completed | #163 | README Audit trail section and diagram, test summary |
| #153 Record Phase 7 completion | closed by the PR that adds this file | this PR | this file |

## Verification
- `ci` and `phase-gate` passed on every PR listed. All PRs were merged by merge commit, and the `protect-main` ruleset (deletion, non_fast_forward, pull_request, required_status_checks) was unchanged after each merge. No commit has a co-author trailer, and no secret was committed. Every PR passed `./scripts/check.sh` before it was pushed.
- Tests (measured, `./scripts/check.sh`, Python 3.14.8, Linux): 17 gate tests, 375 backend tests (89 in the audit files, 90 added in this phase) and 4 frontend tests passed; ruff, mypy, frontend lint and build reported no problems. Per-file counts are in `docs/testing/audit-trail-tests.md`.
- End to end on a real uvicorn server with a temporary database (commands in `docs/audit/api.md` and the README): decision, trace, export, verify ok; payload edit reported at sequence 3 (`payload_changed`); newest events removed reported as `tail_truncated`; unknown decision 404.
- The gate script's predecessor check was run against the live API for a hypothetical Phase 8 PR with Phase 7 treated as complete in memory (result recorded in the PR that adds this file).

## What exists now
- An append-only SHA-256 hash chain with one event per decision stage (five), per model call and per audit read; events hold ids, versions, hashes, labels and counts, never evidence text, model text, self-reported confidence or reasoning.
- A head-hash anchor file that detects removal of the newest events and moves only forward along the same chain.
- Replay of a stored decision from stored evidence, the recorded as-of date and rules version.
- API: trace, JSON export with the head hash, chain and anchor verification; every audit read is logged.

## Measured results (synthetic data, two seeds of 305 applications; details in `docs/testing/audit-evaluation.md`; rerun identical apart from timings)
- Edited payload, deleted middle event, reorder and overwritten hash: 305 of 305 detected per seed by the chain alone. Removal of the newest events: 0 of 305 by the chain alone, 305 of 305 with the anchor. False alarms on untampered traces: 0.
- Replay under the recorded rules version matched 305 of 305 per seed.
- Trace size about 2.1 KB of payload per decision; writing the five events added about 0.3 ms to a 0.9 ms decision on one machine (in-memory SQLite, varies).

## Deviations from the Issue text
- The anchor refresh only moves forward along the same chain (found in #149): without it, a read or a new decision after removal of the newest events would have overwritten the anchor and hidden the removal. The same flaw existed in #146's refresh and was fixed in #149.
- `ConfidenceRecord` now accepts its own computed `calibrated` field on input so an export reads back (found in #148).
- #150 first counted the core scenarios twice and stated 61 of 310; the evaluation (#151) corrected it to 60 of 305.
- A failed read-log append stops the read with a 500 error, as the Issue required; the endpoints therefore need a writable database and anchor file.

## Open items and untested
- **The chain gives tamper evidence only (risk K8). It does not show that decisions are right. Someone who rewrites every event and the anchor file is not detected. Deleting the anchor file starts a new anchor.**
- Not tested: concurrent writers (a race fails on the UNIQUE constraints instead of forking, but this was not exercised), a crash between commit and anchor write beyond the `anchor_behind` report, page-level file edits, large databases (verification walks the whole chain), the audit endpoints without authentication. The evaluation script has no unit test.
- Tampering was simulated in SQL on copies; real attackers and real files were not exercised.
- Outcome ingestion, error attribution (Phase 8), a decision UI (Phase 9) and model-judged contradictions (FR8) are not built. The thresholds and weights proposed in Phases 5 and 6 are still unreviewed by the contributor.

## Next
Phase 8 (Feedback) may start after this PR is merged and the live gate check passes. Phase 8 has no Issues yet and was not started.
