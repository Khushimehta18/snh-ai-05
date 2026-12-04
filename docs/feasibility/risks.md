# Feasibility Risks and Schedule Check

Phase 2 deliverable for Issue #51. Written 2026-12-05. Likelihood and impact are judgments, not measurements.

## Schedule check (the main finding)
- The hackathon deadline in AGENTS.md and the milestones is **2026-12-06**. This document is written on **2026-12-05**, so about one day remains.
- Phases 3 to 11 are still not started: Foundation, Evidence, Decision Engine, Confidence, Audit Trail, Feedback, Frontend, Validation, Submission. Each phase needs its own Issues, branches, pull requests and passing checks, and Phase 3 is a mandatory gate (`AGENTS.md`).
- No estimate of build time was measured. Judgment: the full chain of nine phases cannot be completed with real code, tests and a frontend in the time left. This is a judgment, not a measurement, and it is the contributor's call.
- Options for the contributor (no choice made here):
  1. Confirm whether 2026-12-06 is the true submission deadline and its time zone. This is unchecked; the date in the repository came from the original brief.
  2. Keep the phase-gated process and submit what is complete, stating plainly which components exist. Documentation and design are done; code is not.
  3. Cut scope to a thin vertical slice (one scenario through decision, evidence, audit record) and record in the roadmap that the remaining phases are collapsed. AGENTS.md says phases may not be skipped and gates fail closed, so this needs an explicit contributor decision and a documented gate change through a pull request, never a bypass of the repository protections.
- Whatever is chosen, the submission must not claim components that do not exist.

## Risk register
| ID | Risk | Likelihood | Impact | Mitigation | Checked when |
|---|---|---|---|---|---|
| K1 | Deadline too close for the phase chain (above) | High | High | Contributor decides among the options above | Now |
| K2 | Prompt injection through evidence text | Medium | High | Evidence is data, never instructions (FR6); model output schema-validated (FR18); scenario S4 tests it; model-judged contradictions need deterministic confirmation or human review (FR8) | Phase 4 tests |
| K3 | Too few outcomes for calibration | High | Medium | Beta-Bernoulli update keeps estimates near the prior, sample sizes are reported, seeded numbers are labelled simulated (D6) | Phase 6 |
| K4 | Synthetic data too clean to show real conflicts | Medium | Medium | Scenarios S2 to S4 are built to contain conflicts; state clearly that results do not describe real lending | Data Issue |
| K5 | Gemini free tier limits, terms or models change or throttle | Medium | Medium | Recorded provider keeps tests and demo running; model ID in environment; only synthetic data sent (D7) | Phase 3 spike |
| K6 | Free-tier data is used by the provider to improve products | Certain per the pricing page | Low for synthetic data, high for real data | Never send real personal data; recorded in D7 | Always |
| K7 | Provider API facts unread: terms page, per-model free limits, log-probabilities, structured output | Known gap | Medium | One Phase 3 spike reads them from the provider and records the result with the date | Phase 3 |
| K8 | A hash chain is read as proof of correct decisions | Medium | Medium | Wording limited to tamper evidence (D3, R38) | Documentation review |
| K9 | Single contributor, no second reviewer | Certain | Medium | CI and phase gate, self-review checklist, contributor reviews every merged document | Every PR |
| K10 | Gate scripts claim enforcement not configured | Low | High | Verify required checks live before relying on them; ruleset checked after each merge | Every merge |
| K11 | Fairness risk in loan decisions | Medium | High if claimed | No protected attributes in rules, no fairness claim (requirements, out of scope) | Phase 10 |
| K12 | Research claims rest on vendor statements (SmithDB speed, FIPS, signing) | Known | Low | Not used in decisions; marked vendor claims in `reading-notes.md` | Done |
| K13 | Library versions and compatibility unchecked (Python 3.14 is installed here; FastAPI, Pydantic and client libraries untested on it) | Medium | Medium | Pin versions and run a smoke test in Phase 3 | Phase 3 |

## Spikes planned for Phase 3
1. Provider spike: read free-tier limits in AI Studio, check structured output and log-probabilities, time one extraction round trip. Label as measured with environment and method.
2. Stack smoke test: install pinned versions, start the API, write and verify one hash-chained record.
3. Recorded provider: store outputs for scenarios S1 to S5 and check the pipeline runs with no network.

## What is not known
Actual build effort, library behaviour on the installed Python, provider limits, and whether the deadline can move. No number in this file is a measurement.
