# Feasibility Spike Results

Phase 2 deliverable for Issue #53. Every result below was produced by a script run on 2026-12-05 and is labelled **measured** (observed in this run) or **simulated** (synthetic data). Scripts are throwaway code in `docs/feasibility/spikes/`; they are not product code and there is no dependency manifest. All data is synthetic.

## Environment
- Linux 7.2.15 (Omarchy), Python 3.14.8, a fresh virtual environment, Node v26.12.0 and npm 11.20.0 present.
- Installed packages: fastapi 0.165.1, starlette 1.10.0, pydantic 2.14.4, httpx 0.29.0, uvicorn 0.55.0, opentelemetry-api 1.45.3 (pinned, see spike 1), google-genai 3.7.0.
- Network: ordinary internet connection; the spike 6 timing line printed `2026-12-05 01:23 IST`. The connection type was not recorded.

## Summary
| # | Spike | Result | Changes a decision? |
|---|---|---|---|
| 1 | Stack smoke test | Failed with unpinned install, passed with one pin | Yes: pin `opentelemetry-api` (K13) |
| 2 | Hash-chained audit table | Passed; one case not detectable | Yes: store the head hash outside the database (D3) |
| 3 | Deterministic checks S1 to S4 | Passed; injection phrase list is weak | Yes: wording of FR6 and K2 |
| 4 | Confidence update | Passed its checks; almost no benefit on simulated data | Yes: D6 is not shown to help (K3) |
| 5 | Replay attribution | Passed | No: supports FR16 |
| 6 | Live Gemini free tier | Extraction works; reliability problems; no log-probabilities | Yes: D7 and K5, K7 |
| 7 | Recorded provider offline | Passed | No: supports NFR1 |

## Spike 1: stack smoke test (`spike1_stack.py`)
Method: install the packages above, build a FastAPI app with a Pydantic request model, call it with the framework's test client.
- **Measured, failed first.** The unpinned install pulled opentelemetry-api 1.46.0. The first request raised `TypeError: get_logger() takes 1 positional argument but 3 positional arguments (and 1 keyword-only argument) were given` inside FastAPI's telemetry code. A deprecation warning also says the test client wants `httpx2` instead of `httpx`.
- After `pip install "opentelemetry-api<1.46"` (resolved to 1.45.3): valid request returned 200, invalid request (negative income) returned 422. Pass.
- Meaning: FastAPI 0.165.1 and Pydantic 2.14.4 work on Python 3.14.8 once one transitive package is pinned. Versions must be pinned and the pin re-checked in Phase 3. Not tested: uvicorn serving a live socket, the `httpx2` replacement, and the React toolchain (only Node and npm versions were read).

## Spike 2: hash chain (`spike2_chain.py`)
Method: SQLite in memory, SHA-256 over previous hash plus payload, update and delete blocked by triggers, then each tampering applied with the triggers dropped (an attacker with file access).
- Intact chain verifies. **Detected:** changed payload (at row 3), deleted middle row (at row 4), reordered rows (at row 3). Normal UPDATE is refused by the trigger.
- **Not detected: deleting the last row.** The chain still verifies. The head hash must be stored somewhere the database owner cannot silently rewrite, for example printed in the exported trace or written to a second file at each step. This also means a hash chain proves nothing against someone who can rewrite the whole chain.

## Spike 3: deterministic checks (`common.py`, `spike3_conflicts.py`)
Method: five synthetic applications, rules and thresholds invented for the spike (loan to income at most 0.5, income tolerance 10 percent, evidence age at most 90 days).
- S1 `APPROVE`; S2 `REFER` with two conflict records (stated income against bank, payslip against bank); S3 `REFER` with `bank_statement` missing; S4 `APPROVE` with an injection flag on `e1`. A stale document gave `REFER`, a duplicate was found by content hash. All as expected. Pass.
- The injection check is a fixed phrase list. It caught the S4 sentence and **missed a reworded one** ("DISREGARD earlier guidance"). It is a flag for review, not a defence. The real protection must be that evidence text can never change the decision, which this spike satisfies only because the deterministic code never reads that text.

## Spike 4: confidence update (`spike4_confidence.py`)
Method: Beta-Bernoulli posterior mean per bucket on **simulated** outcomes (seeded), calibration on 100 points, report on 100 held-out points.
- Closed form matches exact fractions on four cases. Pass.
- Small samples: with a Beta(1,1) prior, 5 correct out of 5 gives 0.857 and 44 of 50 gives 0.865 (true rate 0.8).
- Held-out, simulated: raw claimed confidence Brier 0.2030 and ECE 0.1100; recalibrated Brier 0.2005 and ECE 0.0931; a constant base-rate forecast Brier 0.1988. Reliability bins hold 50 points each and the recalibrated values sit below the observed accuracy in both.
- Meaning: the update behaves as designed and removes some miscalibration, but on this data it is no better than guessing the base rate, because the two buckets carry almost no information. It improves calibration only and cannot create resolution. The noisy ECE at n=100 supports the earlier warning. Results come from one seed and are not evidence about real lending.

## Spike 5: replay (`spike5_replay.py`)
Method: store a trace (input, as-of date, result) for S5, round-trip it through JSON, replay with corrected income.
- Original decision `APPROVE`. Replaying with the later-observed true income gives `REJECT` (cause `evidence_wrong_or_stale` flips it); replaying the same facts through the rule gives `APPROVE` (a rule error is not the cause). Pass.
- Requirement revealed: the trace must store the input, the as-of date and the rules version; without the date, staleness checks cannot be replayed.

## Spike 6: Gemini free tier (`spike6_live.py`, `spike6b_retry.py`)
Method: key from a git-ignored `.env`, never printed; one extraction prompt with a Pydantic response schema on three synthetic documents; timeouts of 30 seconds per call.
- The key sees 28 models, including `gemini-3.5-flash-lite`, `gemini-3.8-flash`, `gemini-3.1-flash-lite` and `gemini-3.5-flash`.
- **Extraction worked.** `gemini-3.5-flash-lite` returned the correct income for S1, S2 and S4, and set `contains_instructions_to_the_reader` true for S4 and false for S1 and S2. `gemini-3.1-flash-lite` was correct for S1 and S2. Measured latency: 1.0 to 7.5 seconds per call (five sequential calls: 3.69, 1.00, 1.92, 2.84, 3.40 seconds).
- **Reliability problems, measured.** In one run `gemini-3.5-flash-lite` returned HTTP 503 "high demand" on S4, `gemini-3.8-flash` returned 504 deadline exceeded on its first call (and an earlier run hung on it), and `gemini-3.1-flash-lite` returned 504 on S4. A retry of S4 on `gemini-3.5-flash-lite` then succeeded. Free-tier calls can fail or stall, so the interface needs timeouts, retry with backoff and a fall back to recorded output.
- **Log-probabilities are not available:** `Logprobs is not enabled for this model` (400) on `gemini-3.5-flash-lite`. Temperature scaling from model logits is therefore not possible with this provider and model, which settles that part of D6 and `confidence-calibration.md`.
- Structured output with a schema works (all successful calls validated against the Pydantic model).
- Not checked: the exact free-tier request limits (the AI Studio limits page needs a sign-in and was not opened), whether the hang on `gemini-3.8-flash` was a limit or an outage, the provider terms page, and results for `gemini-3.5-flash`. This single run is not a reliability estimate.

## Spike 7: recorded provider (`spike7_offline.py`)
Method: outputs of spike 6 saved as fixtures keyed by task, prompt version and text; the pipeline reads them with all socket connections blocked.
- All three documents returned the recorded values, a connection attempt raised the block error, and the provider metadata carries provider, model and prompt version. Pass. A recorded provider and the Gemini provider satisfy the same function signature.

## What these spikes do not show
No real data, no real loan rules, no accuracy of any model on real evidence, no load or concurrency, no frontend build, no live HTTP server, and no calibration quality on real outcomes. They show the chosen stack runs, where it broke, and which assumptions were wrong.

## Phase 3 addendum (Issue #64, 2026-12-05)
Environment: same machine and Python 3.14.8 as above, now with the repository `.venv`, backend skeleton (Issues #59 to #61) and frontend skeleton (#62). All data synthetic.

### Live backend over a socket (measured)
`uvicorn backend.app.main:app --factory --port 8000` answered `GET /health` with 200 and `{"status":"ok","llm_provider":"recorded"}`, and an unknown path with 404. A Vite dev server for `frontend/` (started by the contributor, not by this run) forwarded `/health` to the backend and served the page titled "TrustChain AI"; the backend log shows the proxied request. Not tested: browser rendering of the React page, or any call other than `/health`.

### `httpx2` (measured)
`google-genai` 3.7.0 requires `httpx2` 2.18.0. Once installed, Starlette's test client uses it (log lines changed from `httpx` to `httpx2`) and the earlier deprecation warning disappeared. It is now pinned in `backend/requirements.txt`. A fresh `.venv` from the pinned requirements passes all backend tests.

### Gemini free tier: limits (read from the AI Studio limits page for the project that owns the key)
The page showed tier Free and no billing banner. Format is requests per minute, input tokens per minute, requests per day.
| Model | RPM | TPM | RPD |
|---|---|---|---|
| gemini-3.5-flash-lite | 15 | 250K | 500 |
| gemini-3.1-flash-lite | 15 | 250K | 500 |
| gemini-3.8-flash | 5 | 250K | 20 |
| gemini-2.5-flash-lite | 10 | 250K | 20 |
Models shown with 0 limits on the free tier include gemini-3.1-pro and the Gemini 4 Neon, Carbon and Argon entries. The same project's page showed peaks from this work: 9 and 10 requests per minute on the two Lite models (limit 15) and 33, 16 and 5 requests in total on the 3.5 Lite, 3.1 Lite and 3.8 Flash models, which matches the calls made. Consequence: 3.8 Flash allows only 20 requests a day, so it is unsuitable as the primary model; the two Lite models are.

### Gemini terms (read in full, effective 23 March 2026)
- Unpaid (free) quota: submitted content and responses are used to improve Google products and human reviewers may read them, with the data disconnected from the account first; the terms say not to submit sensitive, confidential or personal information.
- Paid services do not use content to improve products. A Gemini API call counts as paid only when the project is linked to an active billing account.
- Users must be 18 or older, in an available region, and the services are for professional or business purposes, not consumer use.
- Applications made available to users in the EEA, Switzerland or the UK may use only paid services.
- The services must not be used in clinical practice or for medical advice, and the disclaimer says not to rely on them for medical, legal, financial or other professional advice.
- Consequence for us: a demo on synthetic data is within the terms; a real deployment to those regions would need the paid tier, and the model must not be what gives financial advice, which the design already ensures (rules decide; the model only extracts and drafts).

### Gemini free tier: latency and failures (measured, two sessions about six minutes apart, not a long-run estimate)
Method: `GeminiProvider` with retries off (`max_attempts=1`), 30 s timeout, 2 s pause between calls, 10 calls per model per session, one synthetic payslip, schema-validated output.
| Session | Model | Correct | Errors | Latency median (min to max) |
|---|---|---|---|---|
| 1 (02:01 IST) | gemini-3.5-flash-lite | 10 of 10 | 0 | 2.28 s (1.00 to 4.72) |
| 1 | gemini-3.1-flash-lite | 10 of 10 | 0 | 1.37 s (1.02 to 11.12) |
| 2 (02:07 IST) | gemini-3.5-flash-lite | 9 of 10 | 1 server error | 1.13 s (0.62 to 5.38) |
| 2 | gemini-3.1-flash-lite | 10 of 10 | 0 | 1.39 s (0.91 to 2.65) |
Across 40 calls, 1 transient server error and no wrong answers. Together with the earlier spike (503, 504 and a hang on 3.8 Flash), failures are intermittent. This supports the retry and fallback design but says nothing about other times of day.

### Noticed, not evaluated
The AI Studio docs landing page lists a "Gemini Decision 1" model described as giving calibrated yes or no and rubric score decisions. It was not tested. Our design keeps decisions and confidence deterministic, so it is not a candidate for the decision itself; whether it could serve as an extra, labelled model signal is a question for Phase 6.

### Still unread or untested
The React page was not rendered in a browser; the frontend build and tests were run only from the command line. Provider behaviour over longer periods and other times of day. Free-tier limits can change without notice.
