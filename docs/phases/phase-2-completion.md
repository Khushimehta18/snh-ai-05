# Phase 2 Completion Record

Verified 2026-12-05 against live GitHub state (Issues, merged PRs and checks listed below). This record is delivered by the PR that closes #56.

## Issues and deliverables
| Issue | State | Merged PR | Deliverable |
|---|---|---|---|
| #25 to #45 (odd numbers) Full-text research deepening, eleven rounds | closed, completed | #26, #28, #30, #32, #34, #36, #38, #40, #42, #44, #46 | `docs/research/reading-notes.md` and updates to the research documents |
| #47 MVP scope and requirements | closed, completed | #48 | `docs/feasibility/requirements.md` |
| #49 Technology stack and decisions | closed, completed | #50 | `docs/feasibility/technology-options.md`, `technology-decisions.md`, stack lines in AGENTS.md and README |
| #51 Feasibility risks and schedule check | closed, completed | #52 | `docs/feasibility/risks.md` |
| #53 Feasibility spikes | closed, completed | #54 | `docs/feasibility/spike-results.md`, `docs/feasibility/spikes/` |
| #55 Data and evaluation feasibility | closed, completed | #57 | `docs/feasibility/data-and-evaluation.md` |
| #56 Record Phase 2 completion | closed by the PR that adds this file | this PR | this file |

Checks: `ci` and `phase-gate` passed on every PR listed. All PRs were merged by merge commit and the `protect-main` ruleset (deletion, non_fast_forward, pull_request, required_status_checks) was unchanged after each merge. No commit carries a co-author trailer.

## What Phase 2 established
- Scope: loan-approval demo on synthetic data, 18 functional and 6 non-functional requirements mapped to the six mandatory components, five demo scenarios.
- Stack: Python with FastAPI and Pydantic, SQLite, a provider-agnostic LLM interface (recorded responses for tests, Gemini free tier as the primary live provider), React for the Phase 9 view, `unittest`.
- Seven spikes were run on 2026-12-05 (measured or simulated, labelled in the results file). Findings that corrected earlier claims: an unpinned install crashed on Python 3.14.8 and needs `opentelemetry-api` pinned below 1.46; a plain hash chain does not detect deletion of the last row, so the head hash must be stored outside the database; the Beta-Bernoulli confidence update did not beat a base-rate forecast on simulated data; the Gemini free tier returned 503 and 504 errors and does not provide log-probabilities, so temperature scaling is out; a phrase list misses reworded injections.

## Feasibility verdict
The deterministic parts (audit chain, conflict and missing-information checks, replay attribution, recorded provider) ran successfully in spikes. The LLM extraction worked on three synthetic documents but the free tier was unreliable in one run. The confidence mechanism has not shown that it adds value; this is a Phase 6 risk, not a blocker. No spike found a reason the MVP cannot be built.

## Not verified or still open
- Free-tier request limits (AI Studio page needs a sign-in) and the Gemini terms page were not read.
- A live HTTP server, the React toolchain and the `httpx2` test-client change were not tested; only Node and npm versions were read.
- The spikes are one run each on one machine; reliability, latency and calibration figures are not estimates for later work.
- Loan rule thresholds were invented for the spikes and need contributor review in Phase 5.
- Fairness is not evaluated and no fairness claim is made.
- Unread research items remain listed at the end of `docs/research/reading-notes.md` (vendor claims, NIST bibliography entries, some hidden tab content).
- The schedule risk (K1) is recorded; on 2026-12-05 the contributor said not to worry about the deadline.

## Next
Phase 3 (Foundation, a mandatory gate) may start only after this PR is merged and the live gate verification passes. Phase 3 has no Issues yet.

## Addendum (Issue #64, Phase 3)
These open items were checked in Phase 3: free-tier limits and the Gemini terms were read, the backend was run over a socket with the dev proxy, the `httpx2` change was observed and pinned, and a second latency session was run. Details and remaining gaps are in the Phase 3 addendum of `docs/feasibility/spike-results.md`.
