# Phase 9 Completion Record

Verified 2026-12-06 against live GitHub state. This record is delivered by the PR that closes #196.

## Issues and deliverables
| Issue | State | Merged PR | Deliverable |
|---|---|---|---|
| #189 Typed API client | closed, completed | #197 | `frontend/src/api/` (types, `getJson`, `api`), dev proxy for the API paths, Phase 9 Issues in the manifest |
| #190 Decision selector | closed, completed | #198 | `pages/DecisionSelector.tsx`, `useLoad.tsx` |
| #191 Decision detail | closed, completed | #199 | `pages/DecisionDetail.tsx` |
| #192 Evidence graph | closed, completed | #201 (see below) | `pages/EvidenceGraph.tsx` |
| #193 Audit trail | closed, completed | #201 | `pages/AuditTrail.tsx` |
| #194 Outcome and attribution panel | closed, completed | #202 | `pages/OutcomePanel.tsx` |
| #195 Frontend tests and end to end run | closed, completed | #203 | `scripts/seed_demo.py`, `e2e/scenarios.e2e.test.tsx`, `docs/testing/frontend-tests.md` |
| #196 Record Phase 9 completion | closed by the PR that adds this file | this PR | this file |

## Verification
- `ci` and `phase-gate` passed on #197, #198, #199, #201, #202 and #203 before they were merged. PR #200 (#192) was stacked under #201, its `phase-gate` run failed once, and it was marked merged by GitHub when #201 merged because its commits were already in #201's branch. Its own `ci` passed. This is a deviation from merging each PR alone.
- Process note: the PRs were opened stacked on each other, which the gate rejects (it requires base `main`). Merging #197 with branch deletion closed #198 automatically; the base branch was restored, #198 reopened and all remaining PRs retargeted to `main` before merging. The `protect-main` ruleset was not changed.
- Tests on merged `main` (measured, 2026-12-06, Windows 11, Python 3.14, Node 24.19.0, run as the steps of `scripts/check.sh` because its Unix venv paths do not exist on this machine): 17 gate tests, ruff and mypy clean (114 source files), 470 backend tests, frontend lint and build clean, 31 frontend tests passed and 10 end-to-end tests skipped.
- End to end on a real uvicorn server (`docs/testing/frontend-tests.md`): 10 of 10 tests passed for S1 to S5 against a temporary database; the audit chain verified at 72 events afterwards.

## What exists now
One decision-detail view: select an application, then a decision, and read its label, reason, confidence with separate components, policy results, missing documents and findings; the evidence graph with provenance, reliability and edges (evidence text rendered as plain text only, tested with injected markup); the ordered audit trail with the chain check and a JSON export link; and the outcome, its error attribution, a pending state and the feedback summary, all labelled simulated.

## Deviations from the Issue text and plan
- The selector takes an application id, because the backend has no endpoint that lists applications.
- The outcome panel shows summary counts only; the read endpoints do not return accuracy or calibration before and after.
- #192 and #193 landed together through #201.

## Open items and untested
- **Backend gap found:** two audit reads at the same moment can return a 500 (`UNIQUE constraint failed: audit_event.previous_hash`), since each read appends a chain event. Not fixed (no backend change in Phase 9); the frontend avoids it. This belongs to Phase 10.
- Rendering was tested in jsdom with real HTTP calls only; no real browser, accessibility or layout check, no authentication, no large audit trails, no concurrent users.
- All data and outcomes are synthetic and simulated; no fairness claim is made.

## Next
Phase 10 (Validation) may start after this PR is merged and the live gate check passes. It was not started.
