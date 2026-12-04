# Phase Gate Tests

Run: `python3 -I -m unittest discover -s tests -v` on 2026-12-04 (Python 3.14.8). Result: 17 tests, all passed.

These tests run `scripts/phase_gate.py` against a mocked GitHub API (`tests/test_phase_gate.py`). They check the gate logic, not live GitHub behavior.

| # | Scenario | Test | Expected | Result |
|---|---|---|---|---|
| 1 | Phase 4 PR while Phase 3 incomplete | test_01 | fail: Phase 3 not complete, Issue #4 not closed | pass |
| 2 | Phase 4 PR after Phase 3 complete | test_02 | no errors | pass |
| 3 | PR references a missing Issue | test_03, test_03b | fail: Issue not found / no `Closes` reference | pass |
| 4 | Wrong Issue phase prefix | test_04 | fail: prefix missing | pass |
| 5 | Unmerged prerequisite PR | test_05 | fail: no merged PR | pass |
| 6 | Failed CI | test_06, test_06b | fail: CI failed / CI missing | pass |
| 7 | Missing phase metadata | test_07, test_07b | fail: manifest missing or invalid | pass |
| 8 | Wrong target branch | test_08 | fail: expected main | pass |
| 9 | Missing phase label | test_09 | fail: phase label | pass |
| 10 | Missing milestone | test_10 | fail: milestone | pass |
| extra | API error while verifying a predecessor | test_11 | fail closed | pass |
| extra | Label script: add, replace, unknown phase | Labels class | deterministic labels only | pass |

## Not yet verified
- Live behavior on GitHub Actions. The gate only runs from `main` (`pull_request_target`), so it first runs after this PR is merged.
- Detecting merged PRs through the issue timeline `cross-referenced` event. It will first be exercised against real data when PR #13 is merged and a later PR runs the gate.
- Required status checks on `main` are not configured until Issue #4 is done.
