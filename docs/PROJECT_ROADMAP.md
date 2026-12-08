# Project Roadmap

Documented state. GitHub is authoritative (`gh issue list`, milestones, `docs/phases/phase-status.json`). Last updated 2026-12-06.

Current phase: 10 (testing and security) is complete; Phase 11 (submission) is next and has not started. Phases 0 to 10 are complete. Phase 10 Issues are #205 to #214.

| Phase | Milestone | Status | Issues | PRs | Blocked by |
|---|---|---|---|---|---|
| 0 Discovery | #1 | complete (verified 2026-12-04) | #1, #2, #3, #4, #17 | #13, #14, #15, #18 | none |
| 1 Research | #2 | complete (verified 2026-12-04) | #5 to #12, #23 | #19, #20, #21, #22, #24 | #2 |
| 2 Feasibility | #3 | complete (verified 2026-12-05) | #25 to #45 (odd), #47, #49, #51, #53, #55, #56 | #26 to #46 (even), #48, #50, #52, #54, #57 and this PR | Phase 1 |
| 3 Foundation (gate) | #4 | complete (verified 2026-12-05) | #59 to #66 | #68, #69, #70, #71, #73, #74, #75 and this PR | Phase 2 |
| 4 Evidence | #5 | complete (verified 2026-12-05) | #77 to #87 | #88 to #97 and this PR | Phase 3 |
| 5 Decision Engine | #6 | complete (verified 2026-12-06) | #99 to #108 | #109 to #117 and this PR | Phase 4 |
| 6 Confidence | #7 | complete (verified 2026-12-06) | #119 to #130 | #131 to #141 and this PR | Phase 5 |
| 7 Audit Trail | #8 | complete (verified 2026-12-06) | #143 to #153 | #154 to #163 and this PR | Phase 6 |
| 8 Feedback | #9 | complete (verified 2026-12-06) | #165 to #176 | #177 to #187 and this PR | Phase 7 |
| 9 Frontend | #10 | complete (verified 2026-12-06) | #189 to #196 | #197 to #203 and this PR | Phase 8 |
| 10 Validation | #11 | complete (verified 2026-12-06) | #205 to #214 | #215 to #223 and this PR | Phase 9 |
| 11 Submission | #12 | in progress | #225 to #231 | | Phase 10 |

## Test results
17 unit tests for the gate and label scripts pass locally (`docs/testing/phase-gate-tests.md`). Gate verified live on #15.

## Documentation status
AGENTS.md, README, project-management docs, manifest and Phase 0 audit exist. Research docs exist under docs/research/. Feasibility docs exist under docs/feasibility/. Architecture docs are pending.

## Risks and outstanding work
See `docs/phases/phase-0-audit.md`. Outstanding: Phase 3 foundation and the open items in `docs/phases/phase-2-completion.md`.
