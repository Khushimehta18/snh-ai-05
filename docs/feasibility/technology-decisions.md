# Technology Decisions

Phase 2 deliverable for Issue #49. This file is the record AGENTS.md requires before any dependency is added. Decisions marked (user) were made by the contributor on 2026-12-05; the rest are recommendations for the contributor to review. Options and reasoning are in `technology-options.md`.

| ID | Decision | Serves | Source | Main risk |
|---|---|---|---|---|
| D1 | Backend in Python with FastAPI and Pydantic models (user) | FR1, FR18, NFR3, NFR4 | spike 1 | Works on Python 3.14.8 only with `opentelemetry-api` pinned below 1.46; pin all versions |
| D2 | SQLite through the standard library, append-only tables for audit, outcomes and evidence | FR4, FR12, FR15 | judgment | Single-writer limits are irrelevant for a demo but would matter at scale |
| D3 | SHA-256 hash chain over audit records, verified by a check command, with the head hash also stored outside the database | FR12, FR14 | R38 (integrity only), spike 2 | Spike 2: edits, deletions and reordering are detected, deleting the last row is not unless the head hash is kept elsewhere; does not prove decisions were right |
| D4 | Relational evidence tables with an edge table and PROV-inspired names | FR4, FR5 | R14 | Mapping to PROV terms must be documented to keep export possible |
| D5 | Policy rules as typed Python functions in a versioned registry; OPA or Cedar deferred | FR2 | R16, R17, R23, R24 | Rules are not separable from code; revisit if rules grow |
| D6 | Decision confidence from stored deterministic components, recalibrated per bucket by a Beta-Bernoulli update; report Brier, a reliability table with counts, and ECE flagged noisy at small N | FR9, FR10, FR11 | R15, R22, R29, R33, R34, spike 4 and 6 | Spike 4 (simulated): improves calibration slightly but no better than a base-rate forecast; log-probabilities are unavailable so temperature scaling is out; seeded numbers are labelled simulated |
| D7 | LLM behind a provider-agnostic interface with three providers: recorded responses (default for tests), Gemini free tier (primary live provider, user), and a later optional provider such as Claude | FR6, FR18, NFR1 | R40, R41, spike 6, 7 | Free tier returned 503 and 504 errors and one hang; needs timeout, retry and fallback to recorded output; data-use terms |
| D8 | React frontend for one decision-detail view, built in Phase 9 (user) | Phase 9 | judgment | Adds a Node toolchain; keep it to one view |
| D9 | Standard-library `unittest` for logic; revisit for the API layer in Phase 3 | NFR5 | existing CI | HTTP tests may need an extra package |
| D10 | Configuration only through environment variables; `.env.example` committed, real keys never | NFR2 | AGENTS.md | None |

## D7 detail: LLM interface and providers
Interface (proposal): one function takes a task name, a versioned prompt and an output schema, and returns validated structured data plus provider, model and prompt version for the audit record. Invalid output is rejected and logged (FR18). Each call has a timeout, bounded retry with backoff and a fallback to recorded output (spike 6 saw 503, 504 and one hang). The model is used only to extract fields from text and to draft explanations. Rules, conflicts that can be checked by value, and confidence stay deterministic. Evidence text is passed as data and never as instructions (FR6, scenario S4).

Providers:
- **Recorded responses.** Stored outputs for the demo scenarios. Tests and offline demos use it, so they need no key and no network.
- **Gemini API, free tier (primary live provider).** Facts below were read on 2026-12-05 from the provider's pricing and rate-limit documentation [R40, R41].
  - Free of charge at the time of reading for `gemini-3.8-flash`, `gemini-3.5-flash-lite` and `gemini-3.1-flash-lite`. The pricing page showed no free tier for the Pro-preview and Gemini 4 Neon and Carbon models; other entries were not individually checked.
  - Free-tier content is used to improve the provider's products ("Yes" in the free column, "No" in the paid column of the pricing table). The linked terms page could not be opened, so the exact terms are unread. Consequence: only synthetic data is ever sent, which already follows from the requirements.
  - Limits are per project, not per key, and are measured in requests per minute, input tokens per minute and requests per day, with the daily quota resetting at midnight Pacific time. The documentation does not state free-tier numbers for these models; it points to a per-project page in AI Studio that needs a sign-in and was not read. The numbers must be read from there in Phase 3. Docs also say limits are not guaranteed and are tighter for experimental and preview models.
  - Model names and availability change often. The model ID is an environment variable, not a constant. Spike 6 tested `gemini-3.5-flash-lite` (correct on three synthetic extractions, 1.0 to 7.5 s per call) and `gemini-3.1-flash-lite` (correct on two, 504 on one); `gemini-3.8-flash` timed out and is limited to 20 requests per day on the free tier, so it is not recommended. Free-tier limits for the two Lite models: 15 per minute and 500 per day (Phase 3 addendum). The choice rests on a small, single run.
  - Measured in spike 6: structured output with a schema works; log-probabilities are **not** available (`Logprobs is not enabled for this model`), so temperature scaling is not possible with this provider. Terms (read 2026-12-05): 18 or older, available regions only, professional use; apps offered to users in the EEA, Switzerland or the UK need the paid tier.
- **Claude API (optional later).** Needs an API key with its own prepaid billing, separate from a Claude Pro subscription (assistant knowledge, not checked against live pages). Not needed for the MVP.

Fallback: if the free tier is rate-limited or withdrawn, the recorded provider keeps the demo working, and any other provider can be added behind the same interface.

## Consequences for Phase 3
- Phase 3 may add dependencies only for D1, D2 (standard library, none), D9 and the minimal HTTP test client if needed. The Gemini client library is added with the first provider spike, not before.
- Closed in Issue #64 (see the Phase 3 addendum in `spike-results.md`): free-tier limits, terms, live server, `httpx2`, and a second latency session. Still open: longer-period provider reliability and rendering the React page in a browser.
- Unverified, not decided here: library versions, the policy thresholds, the frontend build tool.
