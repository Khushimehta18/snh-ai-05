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
| K2 | Prompt injection through evidence text | Medium | High | Spike 3: a phrase list catches the known sentence and misses rewording, so it is only a flag; the protection is that code never reads evidence text. Evidence is data, never instructions (FR6); model output schema-validated (FR18); scenario S4 tests it; model-judged contradictions need deterministic confirmation or human review (FR8) | Phase 4 tests |
| K3 | Too few outcomes for calibration | High | Medium | Beta-Bernoulli update keeps estimates near the prior, sample sizes are reported, seeded numbers are labelled simulated (D6) | Phase 6 |
| K4 | Synthetic data too clean to show real conflicts | Medium | Medium | Scenarios S2 to S4 are built to contain conflicts; state clearly that results do not describe real lending | Data Issue |
| K5 | Gemini free tier limits, terms or models change or throttle | **Observed in spike 6**: 503, 504 and one hang | Medium | Recorded provider keeps tests and demo running; model ID in environment; only synthetic data sent (D7) | Phase 3 spike |
| K6 | Free-tier data is used by the provider to improve products | Certain; confirmed in the terms read 2026-12-05 | Low for synthetic data, high for real data | Never send real personal data; recorded in D7 | Always |
| K7 | Provider API facts unread | Closed for limits and terms in Issue #64 | Low | Structured output works, log-probabilities unavailable, limits and terms recorded in the Phase 3 addendum. Remaining: behaviour over longer periods | Phase 3 addendum |
| K8 | A hash chain is read as proof of correct decisions | Medium | Medium | Wording limited to tamper evidence (D3, R38) | Documentation review |
| K9 | Single contributor, no second reviewer | Certain | Medium | CI and phase gate, self-review checklist, contributor reviews every merged document | Every PR |
| K10 | Gate scripts claim enforcement not configured | Low | High | Verify required checks live before relying on them; ruleset checked after each merge | Every merge |
| K11 | Fairness risk in loan decisions | Medium | High if claimed | No protected attributes in rules, no fairness claim (requirements, out of scope) | Phase 10 |
| K12 | Research claims rest on vendor statements (SmithDB speed, FIPS, signing) | Known | Low | Not used in decisions; marked vendor claims in `reading-notes.md` | Done |
| K13 | Library compatibility on Python 3.14.8 | **Observed in spike 1**: unpinned install crashed (opentelemetry-api 1.46.0 with FastAPI 0.165.1); `httpx2` pulled in by google-genai was also unpinned | Medium | Both pinned in `backend/requirements.txt`; recheck on every upgrade | Phase 3 (done in #59, #63) |

## Spikes
Run on 2026-12-05, results in `spike-results.md`: stack smoke (K13, found a crash), hash chain (found tail truncation undetected), deterministic checks, confidence update (no benefit over base rate on simulated data), replay, live Gemini (K5, K7), recorded provider. Still for Phase 3: free-tier limits in AI Studio, provider terms page, live HTTP server and React toolchain smoke tests.

## What is not known
Actual build effort, provider limits and terms, the React toolchain, and whether the deadline can move. The user said on 2026-12-05 not to worry about the deadline; K1 is kept as recorded. Numbers in this file are judgments except where spike results are cited.
