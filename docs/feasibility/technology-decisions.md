# Technology Decisions

Phase 2 deliverable for Issue #49. This file is the record AGENTS.md requires before any dependency is added. Decisions marked (user) were made by the contributor on 2026-12-05; the rest are recommendations for the contributor to review. Options and reasoning are in `technology-options.md`.

| ID | Decision | Serves | Source | Main risk |
|---|---|---|---|---|
| D1 | Backend in Python with FastAPI and Pydantic models (user) | FR1, FR18, NFR3, NFR4 | judgment | Library versions unchecked until Phase 3 |
| D2 | SQLite through the standard library, append-only tables for audit, outcomes and evidence | FR4, FR12, FR15 | judgment | Single-writer limits are irrelevant for a demo but would matter at scale |
| D3 | SHA-256 hash chain over audit records, verified by a check command | FR12, FR14 | R38 (integrity only) | Detects edits, does not prove decisions were right; wording must not claim more |
| D4 | Relational evidence tables with an edge table and PROV-inspired names | FR4, FR5 | R14 | Mapping to PROV terms must be documented to keep export possible |
| D5 | Policy rules as typed Python functions in a versioned registry; OPA or Cedar deferred | FR2 | R16, R17, R23, R24 | Rules are not separable from code; revisit if rules grow |
| D6 | Decision confidence from stored deterministic components, recalibrated per bucket by a Beta-Bernoulli update; report Brier, a reliability table with counts, and ECE flagged noisy at small N | FR9, FR10, FR11 | R15, R22, R29, R33, R34 | Few outcomes: estimates stay close to the prior, and numbers from seeded data are labelled simulated |
| D7 | LLM behind a provider-agnostic interface with three providers: recorded responses (default for tests), Gemini free tier (primary live provider, user), and a later optional provider such as Claude | FR6, FR18, NFR1 | R40, R41 | Free-tier data use and limits, see below |
| D8 | React frontend for one decision-detail view, built in Phase 9 (user) | Phase 9 | judgment | Adds a Node toolchain; keep it to one view |
| D9 | Standard-library `unittest` for logic; revisit for the API layer in Phase 3 | NFR5 | existing CI | HTTP tests may need an extra package |
| D10 | Configuration only through environment variables; `.env.example` committed, real keys never | NFR2 | AGENTS.md | None |

## D7 detail: LLM interface and providers
Interface (proposal): one function takes a task name, a versioned prompt and an output schema, and returns validated structured data plus provider, model and prompt version for the audit record. Invalid output is rejected and logged (FR18). The model is used only to extract fields from text and to draft explanations. Rules, conflicts that can be checked by value, and confidence stay deterministic. Evidence text is passed as data and never as instructions (FR6, scenario S4).

Providers:
- **Recorded responses.** Stored outputs for the demo scenarios. Tests and offline demos use it, so they need no key and no network.
- **Gemini API, free tier (primary live provider).** Facts below were read on 2026-12-05 from the provider's pricing and rate-limit documentation [R40, R41].
  - Free of charge at the time of reading for `gemini-3.8-flash`, `gemini-3.5-flash-lite` and `gemini-3.1-flash-lite`. The pricing page showed no free tier for the Pro-preview and Gemini 4 Neon and Carbon models; other entries were not individually checked.
  - Free-tier content is used to improve the provider's products ("Yes" in the free column, "No" in the paid column of the pricing table). The linked terms page could not be opened, so the exact terms are unread. Consequence: only synthetic data is ever sent, which already follows from the requirements.
  - Limits are per project, not per key, and are measured in requests per minute, input tokens per minute and requests per day, with the daily quota resetting at midnight Pacific time. The documentation does not state free-tier numbers for these models; it points to a per-project page in AI Studio that needs a sign-in and was not read. The numbers must be read from there in Phase 3. Docs also say limits are not guaranteed and are tighter for experimental and preview models.
  - Model names and availability change often. The model ID is an environment variable, not a constant. A starting choice for the Phase 3 spike is `gemini-3.5-flash-lite`, chosen by judgment because it is the lightest free-tier model and the task is extraction; it is not tested.
  - Unchecked: whether the free tier exposes token log-probabilities (needed for temperature scaling), structured-output support for the chosen model, and any regional or age restriction on the key.
- **Claude API (optional later).** Needs an API key with its own prepaid billing, separate from a Claude Pro subscription (assistant knowledge, not checked against live pages). Not needed for the MVP.

Fallback: if the free tier is rate-limited or withdrawn, the recorded provider keeps the demo working, and any other provider can be added behind the same interface.

## Consequences for Phase 3
- Phase 3 may add dependencies only for D1, D2 (standard library, none), D9 and the minimal HTTP test client if needed. The Gemini client library is added with the first provider spike, not before.
- Spikes to run in Phase 3: read free-tier limits in AI Studio, check structured output and log-probabilities on one model, measure one extraction round trip (label it measured with environment and method).
- Unverified, not decided here: library versions, the policy thresholds, the frontend build tool.
