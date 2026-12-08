# TrustChain AI

Self-auditing AI decision engine. Problem statement SNH-AI-05.

> Status: a hackathon prototype on **synthetic data and simulated outcomes only**. Phases 0 to 11 are complete: the submission materials are in `docs/submission/`. Decisions are made by deterministic rules. A language model is used only in separate extraction and explanation steps that the running web app and API do not call yet. Thresholds, penalties and calibrator settings are proposals pending the contributor's review. See Limitations.

## Overview

TrustChain AI is a self-auditing AI decision engine for the SNH hackathon (AI track, project ID SNH-AI-05). It records how each decision was reached, not just the result.

## Problem statement

AI systems produce answers, but it is hard to judge how trustworthy a specific decision is. The system must output an audit trail (evidence, justifications, uncertainty, conflicts, policy constraints, decision, outcome), compare predictions with actual outcomes and update future confidence.

## Problem significance

A decision that cannot be inspected cannot be corrected. Provenance and measured calibration make decisions reviewable.

## Proposed solution

Six components: Decision Engine, Evidence Graph, Confidence Mechanism, Audit Trail, Outcome Feedback, Error Attribution. All six exist (Phases 4 to 8); outcome feedback and error attribution run on simulated outcomes only.

## Features

Implemented (Phase 4, Evidence Graph component, synthetic data only):
- Submit an application with documents; each is stored as raw evidence with source, content hash and timestamps.
- Deterministic verification into verified or rejected, with reason and actor, history kept.
- Evidence text treated as untrusted data; a phrase-list injection flag (it misses rewording).
- Model field extraction stored as interpretations apart from evidence, with provider, model and prompt version.
- Edges between evidence and a graph read endpoint.
- Seeded synthetic data generator with planted problems, and a measured evaluation.

Implemented (Phases 5 and 6, synthetic data only):
- Rule-based decisions (APPROVE, REJECT, REFER) with every rule result stored, under versioned rules (`rules-v1`, `rules-v2`).
- Deterministic detection of income conflicts, employer mismatches, stale documents, duplicate documents and impossible dates, stored as findings with graph edges.
- Evidence confidence from four visible components, and decision confidence from a Beta-Bernoulli calibrator that starts at its prior until outcomes exist.
- Calibration metrics (Brier, reliability table, ECE, resolution, base-rate baseline) and an evaluation on simulated outcomes.

Implemented (Phase 7, synthetic data only):
- A SHA-256 hash chain of audit events for every decision stage and model call, a head-hash anchor file, replay of a stored decision, a trace and JSON export API, and read logging (see Audit trail).

Implemented (Phase 8, simulated outcomes only):
- Outcomes reported later, append-only, judged right or wrong under a versioned rule; per-bucket recalibration with a new calibrator version; error attribution to one of seven causes by replaying the decision with corrected inputs; a summary that excludes pending decisions and counts them (see Outcome feedback and Error attribution).

Implemented (Phase 9): a React view of one decision (decision detail, evidence graph with provenance, audit trail with chain check, outcome and attribution), checked end to end on S1 to S5 (`docs/testing/frontend-tests.md`; `python -m scripts.seed_demo URL` seeds the scenarios).

Implemented (Phase 10): input limits and strict types, an optional shared API token, an optional rate limit, an injection regression suite, a secrets scan in CI and a self security review.

Not implemented: model-judged contradictions, an API route that runs the model extraction or explanation, user accounts and roles, a list-applications endpoint, a screen for submitting applications (they are submitted through the API).

## Architecture

Evidence flow as built in Phase 4:

```mermaid
flowchart LR
    C[Client] -->|POST /applications| I[Ingestion: validate, hash, flag]
    I --> R[(SQLite: raw evidence, append-only)]
    R --> V[Verify: deterministic rules]
    V -->|status events| R
    R --> X[Extract: LLM reads wrapped text]
    X -->|interpretations| R
    R --> G[GET graph: evidence, status, edges]
```

The model is only used in the Extract step and never decides anything. Table design: `docs/evidence/data-model.md`.

Decision flow as built in Phase 5:

```mermaid
flowchart LR
    E[(Verified evidence)] --> A[Assemble: verified only, list missing documents]
    A --> P[Rules: required documents, loan to income, minimum income]
    P --> D{Precedence}
    D -->|missing evidence| F[REFER]
    D -->|hard rule failed| J[REJECT]
    D -->|all passed| Y[APPROVE]
    F --> S[(decision and rule_result, append-only)]
    J --> S
    Y --> S
    S -.->|facts only, no evidence text| M[LLM drafts explanation]
    M -.-> X[(decision_explanation)]
```

Solid arrows are the decision path; dotted arrows are the explanation, which nothing in the decision path reads. The confidence flow is under Confidence mechanism; the audit trail is under Audit trail; feedback and attribution are under Outcome feedback and Error attribution.

## Decision workflow

Phase 5 built the decision engine. A decision is made in three steps: assemble the input from verified evidence (raw and rejected evidence is excluded and counts as missing), evaluate the versioned rules, apply a fixed precedence. The pipeline in `backend/app/decision/pipeline.py` is a pure function with no model, clock or randomness, so the same stored input, date and rules version give the same decision. Every rule result is stored with the decision, and a new run adds a new decision and keeps the earlier ones.

| Rule | Kind | Passes when | Proposed threshold |
|---|---|---|---|
| `required_documents` | completeness | payslip, bank statement and identity document are all verified | three documents |
| `loan_to_income` | hard | requested amount divided by stated income is at most the limit | 0.5 |
| `min_income` | hard | stated income is at least the minimum | 30000 |
| `document_freshness` (v2 only) | freshness | no required document is older than the limit at the as-of date | 90 days |
| `income_consistency` (v2 only) | conflict | no high-severity finding exists (documents agree with the stated income within the tolerance) | 10 percent |

**The thresholds are proposals by the project, not measured and not from any lender, pending review by the contributor** (`backend/app/policy/rules_v1.json` says so). Precedence: a failed completeness rule gives REFER even if a hard rule also fails; under `rules-v2` a stale required document gives REFER (`stale_evidence`) and an unresolved high-impact conflict gives REFER (`unresolved_conflict`), both before a hard rule; a rule that cannot be applied gives REFER; a failed hard rule gives REJECT; otherwise APPROVE. The label is REFER (send to a person), not NEEDS_REVIEW.

Under `rules-v1` the engine reads the stated income and amount and the document checklist only, so an application like scenario S2 (bank income far below stated income) is approved; in the synthetic evaluation 97 of 172 and 100 of 161 approvals on the two seeds carried such a planted problem (simulated). `rules-v2` (Phase 6, `docs/confidence/rules-v2.md`) adds conflict and freshness rules: an unresolved high-impact conflict or a stale required document gives REFER, and S2 is then referred. The v2 thresholds (income tolerance 10 percent, document age limit 90 days) are also proposals pending review. S5 (income overstated consistently everywhere) is still approved. Nothing here says approvals are sound or measures lending accuracy.

Free text in evidence cannot change a decision: no rule or input field reads it (`docs/decision/safeguards.md`). After a decision, the model can draft a short explanation from structured decision facts only; it is stored apart and never read by the rules (`docs/decision/explanation.md`, not yet exposed through the API). Details: `docs/decision/data-model.md`, `input-assembly.md`, `policy-rules.md`, `pipeline.md`, `api.md`.

## AI approach

The design separates what a model reads from what decides.

| Step | Who does it | Where it runs today |
|---|---|---|
| Verify evidence, detect conflicts, apply rules, choose APPROVE, REJECT or REFER | deterministic code | API |
| Evidence and decision confidence, recalibration, error attribution | deterministic code | API |
| Extract fields from document text | language model, output schema-validated and stored as an interpretation | library step and scripts, not an API route |
| Draft an explanation of a stored decision | language model, given structured facts only | library step and scripts, not an API route |

So a decision in the running app involves no model call. This is deliberate for the decision itself (it is repeatable and replayable, and text in a document cannot talk it into an answer), but the two model steps are not yet part of the live flow. The recorded answers in the tests came from `gemini-3.5-flash-lite`; the live provider is not exercised in CI.

## Evidence provenance

Each document is stored as raw evidence with its source, a SHA-256 content hash, the source time and the receipt time. Status (raw, verified, rejected) is a history of events, not an edited field, set by deterministic rules in `backend/app/evidence/verify.py`; model output is stored separately as an interpretation with provider, model and prompt version. Tables and the PROV mapping: `docs/evidence/data-model.md`. Evidence text is treated as untrusted data: it is delimited before a model sees it and a phrase-list flag marks likely instructions for review. The flag misses rewording and is not a defence; see `docs/evidence/untrusted-evidence.md` for what it does and does not do.

## Confidence mechanism

Phase 6 added conflict detection and confidence. Four different quantities are kept apart:

| Quantity | Meaning | Used? |
|---|---|---|
| Model confidence | what a model says about itself | never an input |
| Evidence confidence | how good the evidence is: reliability, coverage, freshness and consistency, combined by product (`docs/confidence/evidence-confidence.md`) | yes, a transparent score, not a probability |
| Decision confidence | probability that the decision is judged correct, from a Beta-Bernoulli update per bucket (decision label plus evidence band) with the evidence confidence as the prior (`docs/confidence/decision-confidence.md`) | yes; equals the prior until outcomes exist |
| Calibration quality | Brier score, reliability table, ECE, resolution against a base-rate baseline (`docs/confidence/calibration-metrics.md`) | evaluation only |

```mermaid
flowchart LR
    E[(verified evidence)] --> D[detectors: income, employer, date, stale, duplicate]
    D --> F[(findings and edges)]
    E --> C[evidence confidence]
    F --> C
    F --> R[rules-v2: REFER on conflict or stale]
    E --> R
    R --> L[decision]
    C --> P[decision confidence, bucket prior and counts]
    L --> P
    L --> S[(decision, findings and confidence in one transaction)]
    P --> S
```

Detectors and thresholds (all proposals by the project, not measured and not from any lender, pending the contributor's review; each is in a versioned config file that says so):

| Detector or setting | Rule | Value | Where |
|---|---|---|---|
| Income mismatch (high severity) | relative difference between stated income and a document, or between documents, above the tolerance | 0.10 | `rules_v2.json` |
| Employer mismatch (low severity) | documents name different employers | n/a | `detect.py` |
| Temporal (high severity) | document dated after the as-of date, or its period does not match its date | n/a | `detect.py` |
| Stale (low severity; REFER if the document is required) | age at the as-of date above the limit | 90 days | `rules_v2.json` |
| Duplicate (low severity) | identical content in two documents of one type | n/a | `detect.py` |
| Conflict penalty | consistency factor per finding | 0.5 high, 0.9 low | `confidence_v1.json` |
| Prior strength, band edges | calibrator | 4; 0.5 and 0.8 | `calibrator_v1.json` |

What is measured (simulated, `docs/testing/confidence-evaluation.md`, two seeds of 310 applications): all planted income conflicts and stale documents were found with no false alarms, and 91 of 172 and 93 of 161 Phase 5 approvals are now referred. On simulated outcomes the calibrated decision confidence did not beat a base-rate forecast and its resolution was near zero, so confidence here shows how much evidence supports a decision, not which decisions are right. Limits: S5 (income overstated consistently everywhere) is not detected; duplicate and temporal detection are unit-tested only; model-judged contradictions are deferred; no confidence has been calibrated on real outcomes; the findings and confidence read no free text or model output (`docs/confidence/safeguards.md`).

Example, run against a local server (Phase 6 example on 2026-12-06): submit a payslip with income 60000 and a bank statement with income 31000, verify, then decide. The result is REFER `unresolved_conflict` under the default `rules-v2` with two high `income_mismatch` findings (relative difference 0.4833), evidence confidence 0.139, decision confidence 0.139 and `calibrated` false; the same stored application with `"rules_version": "rules-v1"` is APPROVE `all_rules_passed`; an unknown version returns 422 `unknown_rules_version`.

```bash
curl -s -X POST http://127.0.0.1:8000/applications -H 'content-type: application/json' -d @docs/confidence/example-application.json
curl -s -X POST http://127.0.0.1:8000/applications/1/verify
curl -s -X POST http://127.0.0.1:8000/applications/1/decision -H 'content-type: application/json' -d '{"as_of": "2026-12-05"}'
curl -s http://127.0.0.1:8000/applications/1/findings
curl -s -X POST http://127.0.0.1:8000/applications/1/decision -H 'content-type: application/json' -d '{"as_of": "2026-12-05", "rules_version": "rules-v1"}'
```

Details: `docs/confidence/` (data model, conflict detection, stale and duplicate detection, rules-v2, evidence confidence, decision confidence, metrics, API, safeguards).

## Audit trail

Every decision run appends five events to one hash chain: `evidence_assembled`, `findings`, `rules`, `confidence`, `decision`. Each model call appends a `model_call` event, and each audit read appends a `read` event. An event holds ids, versions, hashes, labels and counts. It never holds evidence free text, document content, model text, a model's own confidence or reasoning.

```mermaid
flowchart LR
    R[run_decision] --> T[(decision, rules, confidence: one transaction)]
    R --> E[(audit_event: five stage events, same transaction)]
    X[extraction or explanation] --> M[(model_call event)]
    E --> A[anchor file: newest sequence and hash]
    G[GET audit, export, verify] --> L[(read event)]
    G --> V[verify chain and anchor]
    E --> P[replay: rebuild the decision from stored evidence]
```

Each event stores the SHA-256 of its payload, the previous event's hash and its own hash over those and its stage and sequence. Editing, deleting or reordering an event breaks the chain from that point. Removing the newest events does not break the chain, so the newest sequence and hash are also written to a file outside the database (`AUDIT_HEAD_PATH`, default `<DATABASE_PATH>.audit-head`); the anchor only moves forward along the same chain.

**What this gives: tamper evidence only.** It does not show that a decision was right, and someone who rewrites every event and the anchor file is not detected.

| Stage event | Holds |
|---|---|
| `evidence_assembled` | ids and content hashes of evidence used and excluded, as-of date, hash of the whole input |
| `findings` | detector version, kinds and ids |
| `rules` | rules version and every rule result |
| `confidence` | formula and calibrator versions, prior, bucket counts, components |
| `decision` | label, reason code, decision id |
| `model_call` | task, provider, model, prompt version, fallback flag, error class |
| `read` | kind (trace, export, verify), decision id, outcome |

Example, run on a real server with a temporary database (S2: payslip income 60000, bank income 31000): `curl -s localhost:8000/decisions/1/audit` listed sequences 1 to 5 plus the read event as 6, then `curl -s localhost:8000/audit/verify` returned `{"ok":true,...,"anchor":{"ok":true,"status":"ok","database_sequence":7,"anchor_sequence":7}}`.

Replay (`backend/app/audit/replay.py`) rebuilds a stored decision from the stored evidence, the recorded as-of date and rules version, and reports `match` or names the differences. Measured on two synthetic seeds (`docs/testing/audit-evaluation.md`, rerun identical apart from timings): edits, deletions, reorders and overwritten hashes were detected in 305 of 305 traces per seed by the chain alone; removal of the newest events in 0 of 305 by the chain alone and 305 of 305 with the anchor; replay matched 305 of 305 per seed; no false alarms. Details: `docs/audit/` (data model, hash chain and anchor, stages, replay, API, safeguards). Tests: `docs/testing/audit-trail-tests.md`.

Concurrent audit writers are serialized by the write lock (`test_audit_concurrency.py`). Not covered: a crash between commit and anchor write, page-level file edits, authentication of the audit endpoints, and large databases (verification walks the whole chain). Outcomes and error attribution are Phase 8.

## Outcome feedback

An outcome is reported later with `POST /decisions/{id}/outcome` and stored append-only; a correction is a new row and the newest wins. Whether the decision was right follows a versioned rule (`outcome_rules_v1.json`, a proposal pending review): APPROVE is right when `repaid`, REJECT when `defaulted` (a counterfactual, accepted only as simulated), REFER when the human reviewer then rejects. Decisions with no outcome are pending, are excluded from every metric and are counted (`GET /feedback/pending`).

```mermaid
flowchart LR
    O[POST outcome] --> C{Right or wrong under outcome-rules-v1}
    C --> R[Recalibrate the decision's bucket once: new calibrator version]
    C -->|wrong| A[Attribute: replay with corrected inputs]
    O --> E[(outcome event)]
    R --> V[(recalibration event)]
    A --> T[(attribution event)]
    O --> D[(outcome row, append-only)]
    R --> S[(calibration_state row)]
    A --> M[(error_attribution row)]
```

Everything on the right of one POST is written in one transaction. Each decision adds at most one observation to its bucket (its newest verdict); only the calibration counts change, never a rule threshold or a model, and the reporter's note is untrusted text that no rule or model reads (only its hash is audited). **All outcomes in this project are simulated**: a stated rule over the generator's planted facts and the true income, with a seeded 10 percent flip.

Measured on two synthetic seeds of 305 applications (`docs/testing/feedback-evaluation.md`, every number SIMULATED, rerun identical): 275 decisions with an outcome and 30 pending excluded per seed; decision accuracy 91% and 93% against a ceiling of about 0.90 set by the simulated 10 percent flip (the engine agrees with the oracle almost always); held-out Brier before recalibration 0.433 and 0.417, after 0.080 and 0.071, against a constant base rate of 0.080 and 0.061, so calibration fixed miscalibration and gave no resolution beyond the base rate. Details: `docs/feedback/` (data model, outcomes, recalibration, API, metrics, simulation, safeguards). Tests: `docs/testing/feedback-tests.md`.

Not covered: real outcomes, real reviewers (the reviewer is treated as reading ground truth), concurrent writers, authentication, and a check that the outcome table matches the audit events (an edited outcome row is not detected by the chain).

## Error attribution

A wrong decision is attributed to a primary cause and an optional different secondary cause (`attribution-v1`, `docs/feedback/attribution.md`). The stored evidence is reassembled under the recorded as-of date and rules version and the pure decision function is rerun with one correction at a time from an explicit simulated ground truth (`corrections`): supply missing documents (`evidence_missing`), replace stored incomes, dates and the stated income (`evidence_wrong_or_stale`), rerun conflict detection at half the tolerance (`conflict_undetected`); if no input explains it the cause is `policy_rule_error`; a manual flag gives `outcome_unreliable`. `calibration_error` (a confidently wrong decision) and `model_judgment` (a stored interpretation disagrees with the stored income) can only be secondary, because the decision never reads a model.

| Cause | Meaning |
|---|---|
| `evidence_missing` | a document that existed was missing or unverified |
| `evidence_wrong_or_stale` | stored incomes, dates or stated income differ from the truth |
| `conflict_undetected` | a conflict existed within the detection tolerance |
| `policy_rule_error` | the rules gave the wrong verdict on right facts (also the answer when no truth is supplied) |
| `model_judgment` | secondary: a model interpretation disagrees with the stored income |
| `calibration_error` | secondary: wrong with confidence at or above the high band |
| `outcome_unreliable` | the outcome label itself is flagged |

Example, run on a real server with a temporary database: S5 (income stated and documented as 60000, true income 40000) was approved with no finding; a `defaulted` outcome with no corrections was attributed to `policy_rule_error`, and the same outcome with the true income and documents to `evidence_wrong_or_stale` (the corrected replay decides REJECT). Measured on planted wrong decisions (SIMULATED, two seeds): 18 of 18 visible cases attributed to the planted cause against 4 of 18 for always naming the most common cause, and 0 of 4 blind cases, which the method cannot see without the truth. Limits: the corrections are simulated ground truth that nobody supplies in real life; one correction at a time plus one combination.

## Technology stack

Chosen in Phase 2 (see `docs/feasibility/technology-decisions.md`) and implemented as skeletons in Phase 3:
- Backend: Python 3.14, FastAPI, Pydantic, `unittest`, ruff and mypy (versions pinned in `backend/requirements.txt` and `backend/requirements-dev.txt`).
- Database: SQLite through the standard library.
- LLM: a provider-agnostic interface with a recorded provider and a Gemini provider.
- Frontend: React, TypeScript and Vite in `frontend/`, tested with Vitest.

## Models and providers

The LLM is used only to extract fields from text and to draft explanations; it never makes the decision. Providers live in `backend/app/llm/`:
- `recorded` (default): returns stored outputs, needs no key and no network. Tests use it.
- `gemini`: Google Gemini through the free tier, with a 30 second timeout, up to three attempts with backoff, and fallback to recorded output when the service stays unavailable. Choose it with `LLM_PROVIDER=gemini` and a key in `GEMINI_API_KEY`.

The extraction step (`backend/app/evidence/extract.py`, prompt `extract-evidence-v1`) stores model answers as interpretations apart from evidence; see `docs/evidence/extraction.md`. Recorded answers for the core scenarios were captured from `gemini-3.5-flash-lite` with `scripts/record_extractions.py`.

The explanation step (`backend/app/decision/explain.py`, prompt `explain-decision-v1`) drafts two or three sentences about a stored decision from structured decision facts only, never evidence text. The answer is schema-validated and stored apart from the decision (table `decision_explanation`) with provider, model and prompt version; a failure is stored as an error and the decision is untouched. Recorded answers for the core scenarios were captured from `gemini-3.5-flash-lite` with `scripts/record_explanations.py` (3 distinct decision texts, because S1, S2 and S4 share the same facts). It is not yet exposed through the API; see `docs/decision/explanation.md`.

Only synthetic data may be sent to the free tier: its terms allow Google to use submitted content to improve its products. Limits and measurements are in `docs/feasibility/spike-results.md`.

## Datasets

Synthetic only. A seeded generator in `backend/app/evidence/generator.py` produces applications with planted problems and labels (stored fixture in `backend/tests/fixtures/`). Details and limits are in `docs/evidence/synthetic-data.md`. No real data is used.

## Database architecture

Every table and column is listed in `docs/submission/database-schema.md`, generated from the migrations.

SQLite, opened through `backend/app/db/connection.py`. Ordered SQL migrations in `backend/app/db/migrations/` are applied once each and recorded in a `schema_version` table by `backend/app/db/migrate.py`. Migration `0002` adds the evidence tables: `application`, `source`, `evidence`, `evidence_status_event`, `interpretation` and `edge`. They are append-only (a status change is a new event row), and model output is stored apart from evidence. The tables, rules and the mapping to W3C PROV are in `docs/evidence/data-model.md`. `backend/app/evidence/repository.py` writes and reads them (canonical content hash, one transaction per write); the API opens the database file per request and applies migrations at startup. Migration `0003` adds `decision` and `rule_result`, append-only; a new run adds a new decision row and keeps the history (`docs/decision/data-model.md`). Migration `0005` adds `finding`, `confidence_record` and `calibration_state`, append-only; a finding is idempotent for the same detector version and as-of date, and confidence components are separate columns (`docs/confidence/data-model.md`). Migration `0006` adds `audit_event`, append-only, with hash columns and a unique sequence so the chain cannot fork. `backend/app/audit/chain.py` computes and verifies the SHA-256 chain (tamper evidence only; `docs/audit/hash-chain.md`); `backend/app/audit/anchor.py` keeps the head hash in a separate file so removal of the newest events is detected (`docs/audit/hash-chain.md`). Each decision run adds five stage events in its own transaction, and each model call adds a metadata-only event (`docs/audit/stages.md`). The trace, a JSON export and the chain check are served by `docs/audit/api.md`; replay of a stored decision is `docs/audit/replay.md`. Migration `0007` adds `outcome` and `error_attribution`, append-only (a correction is a new row; all outcomes are synthetic and simulated, `docs/feedback/data-model.md`).

## Installation

Needs Python 3.14 (CI and development), Node.js 24 or 26 with npm (CI uses Node 26) and Git. No API key is needed. These steps were run from a fresh clone on Windows 11 with Python 3.14, Node 24.19.0 and npm 11.17.0 on 2026-12-08; the Linux commands are the ones CI uses, apart from the virtual environment.

```bash
git clone https://github.com/Khushimehta18/snh-ai-05.git
cd snh-ai-05
```

Windows (PowerShell):

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
cd frontend; npm ci; cd ..
```

Linux or macOS:

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements-dev.txt
(cd frontend && npm ci)
```

`.env` is optional. Copy `.env.example` to `.env` only to change a setting, for example to use the Gemini provider in the recording scripts.

## Environment configuration

Read from environment variables or a git-ignored `.env`. Names and defaults (see `.env.example`):

| Variable | Default | Meaning |
|---|---|---|
| `GEMINI_API_KEY` | empty | Key for the Gemini provider. Never commit it. |
| `API_TOKEN` | empty | If set (16 or more characters), every route except `/health` needs `Authorization: Bearer <token>`. Empty means the API is open. See `docs/security/authorization.md`. |
| `RATE_LIMIT_PER_MINUTE` | `0` | Requests allowed per client address per minute (in this process only). `0` turns it off; over the limit the API answers 429 with `Retry-After`. See `docs/security/rate-limiting.md`. |

| `LLM_PROVIDER` | `recorded` | `recorded` or `gemini` |
| `LLM_MODEL` | `gemini-3.5-flash-lite` | Gemini model name |
| `LLM_TIMEOUT_SECONDS` | `30` | Per-call timeout for the Gemini provider |
| `POLICY_CONFIG_PATH` | empty | Path to a policy rules JSON file; empty uses the packaged rules, with `rules-v2` as the default version. A bad file stops startup |
| `CONFIDENCE_CONFIG_PATH` | empty | Path to a confidence settings file; empty uses the packaged `confidence_v1.json` |
| `CALIBRATOR_CONFIG_PATH` | empty | Path to a calibrator settings file; empty uses the packaged `calibrator_v1.json` |
| `DATABASE_PATH` | `trustchain.db` | SQLite file; created and migrated at startup (git-ignored `*.db`) |
| `AUDIT_HEAD_PATH` | empty | File that holds the newest audit sequence and hash outside the database; empty means `<DATABASE_PATH>.audit-head` |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR` |

Security: the review, its threat table and its limits are in `docs/security/security-review.md` (a self review, not an audit); the detail records are `secrets.md`, `input-validation.md`, `authorization.md`, `rate-limiting.md`, `injection-regression.md` and `dependencies.md` in `docs/security/`.

## Running the application

Use two terminals, both starting in the repository root.

Backend (Windows, then Linux or macOS):

```powershell
.\.venv\Scripts\uvicorn.exe backend.app.main:app --factory --port 8000
```

```bash
.venv/bin/uvicorn backend.app.main:app --factory --port 8000
```

Frontend:

```bash
cd frontend
npm run dev
```

Then load the five demo scenarios in a third terminal and open the address that the frontend printed (normally http://localhost:5173). Use `.\.venv\Scripts\python.exe` on Windows and `.venv/bin/python` elsewhere:

```bash
.venv/bin/python -m scripts.seed_demo http://127.0.0.1:8000
```

The script prints the application id of each scenario. Enter an id under "Application id", choose "Find decisions" and open a decision. With an empty database the ids are 1 to 5, in order S1 to S5.

The frontend dev server proxies `/health`, `/applications`, `/decisions`, `/audit` and `/feedback` to the backend on port 8000. The typed API client is in `frontend/src/api/`; set `VITE_API_BASE` to call a backend at another origin (default: same origin, through the proxy). The web view does not send an `API_TOKEN`, so leave the token unset when using it. The Vite warning about `configLoader: 'native'` does not affect the app.

## API overview

The full reference, with request bodies, responses and errors, is generated from the code: `docs/submission/api-reference.md` (a test fails if it drifts). The running server also serves `/docs`.

| Method and path | Purpose |
|---|---|
| `GET /health` | status and the configured LLM provider |
| `POST /applications` | submit an application with its documents; returns 201 with the application id and, per document, the evidence id, whether it was newly stored and its content hash |
| `GET /applications/{id}` | the application and its evidence count |
| `POST /applications/{id}/edges` | store a `supports`, `contradicts`, `duplicates` or `derived_from` edge between two evidence items of the application |
| `GET /applications/{id}/graph` | the application, its evidence (status, reliability, interpretations) and edges |
| `POST /applications/{id}/verify` | run the deterministic checks on every raw item; returns status and reason per item, and whether this call changed it |
| `GET /applications/{id}/evidence` | the stored evidence with source time, receipt time, content hash, current status, source reliability and its basis |
| `POST /applications/{id}/decision` | run the decision on the verified evidence and store it with every rule result, the findings and the confidence record; optional body `{"as_of": "2026-12-05", "rules_version": "rules-v1"}`, defaults today (UTC) and `rules-v2`; returns 201 with `confidence`; 422 `unknown_rules_version` for an unknown version |
| `GET /applications/{id}/decision` | the latest decision with its confidence, or 404 if none |
| `GET /applications/{id}/decisions` | every decision of the application, oldest first |
| `GET /applications/{id}/findings` | the stored findings (kind, severity, evidence ids, details, detector version) |
| `GET /decisions/{id}/audit` | the audit events of a decision in chain order; every audit read is itself logged as a `read` event |
| `GET /decisions/{id}/audit/export` | JSON export (`audit-export-v1`) with the head hash, chain check, decision, confidence, findings and events |
| `GET /audit/verify` | chain and anchor check; reports the first broken event or a truncated tail |
| `POST /decisions/{id}/outcome` | report a (simulated) outcome; returns whether the decision was right, the bucket recalibration and, for a wrong decision, its attribution |
| `GET /decisions/{id}/outcome` | the newest outcome and the history |
| `GET /feedback/pending` | decisions with no outcome yet, excluded from outcome metrics |
| `GET /decisions/{id}/attribution` | why the newest outcome's decision was wrong: primary and optional secondary cause |
| `GET /feedback/summary` | right and wrong per label, counts per cause, pending count |

A submission is stored in one transaction: all of it or nothing. Every document arrives with status `raw`. The client cannot set the injection flag or a status. Identical content within one application is stored once and reported with `created: false`. Source reliability comes from a proposal table (`backend/app/evidence/reliability.py`), not from the client. Every error response has the shape `{"error": {"code": "...", "message": "...", "details": ...}}`: 422 `validation_error`, 404 `not_found`, 500 `storage_error` or `internal_error`.

Example (run against a local server, see Running the application):

```bash
curl -s -X POST http://127.0.0.1:8000/applications -H 'content-type: application/json' -d '{
  "stated_income": 60000, "requested_amount": 20000,
  "documents": [{"doc_type": "payslip", "content": {"income": 60000}, "free_text": "Payslip. Acme Ltd.",
                 "source_timestamp": "2026-11-20", "source": {"name": "Acme payroll", "source_type": "payslip"}}]}'
```

To get a decision, submit all three required documents (payslip, bank statement, identity document), verify, then decide. With only the payslip above the result is REFER (missing evidence):

```bash
curl -s -X POST http://127.0.0.1:8000/applications/1/verify
curl -s -X POST http://127.0.0.1:8000/applications/1/decision -H 'content-type: application/json' -d '{"as_of": "2026-12-05"}'
curl -s http://127.0.0.1:8000/applications/1/decision
```

## Testing

Linux or macOS, one command in the same order as CI:

```bash
./scripts/check.sh
```

`check.sh` expects `.venv/bin`, so on Windows run its steps from PowerShell:

```powershell
python -I scripts/scan_secrets.py --history
python -I -m unittest discover -s tests
.\.venv\Scripts\ruff.exe check --config backend/pyproject.toml backend
.\.venv\Scripts\mypy.exe --config-file backend/pyproject.toml
.\.venv\Scripts\python.exe -W ignore -m unittest discover -s backend/tests -t .
cd frontend; npm run lint; npm run build; npm test
```

Measured on 2026-12-08 from a fresh clone (Windows 11): 521 backend tests, 23 gate and scanner tests, and 35 frontend tests passed; 10 end-to-end tests were skipped because they need a seeded live server (`docs/testing/frontend-tests.md`). The backend tests took about 3 minutes. No line or branch coverage is measured.

The app was also driven in a real browser (Microsoft Edge) on all five scenarios: `docs/submission/browser-check.md`.

Requirements are traced to test files, with gaps, in `docs/testing/traceability.md`. Test notes and the generated evaluations are in `docs/testing/`. The evaluation scripts (`scripts/evaluate_*.py`) need no network; `scripts/evaluate_evidence.py --live` calls Gemini with the key from `.env` on synthetic text only.

## Evaluation metrics

Everything here is **simulated** on synthetic data with two seeds. It tests the machinery and says nothing about real lending.

| What | Result | Source |
|---|---|---|
| Decision engine agreement with an independent calculation | 310 of 310 on both seeds; majority-class baseline 55% and 52%. Both sides use the same proposed thresholds, so this checks the wiring | `docs/testing/decision-evaluation.md` |
| Planted income conflicts and stale documents found | recall 1.00 on both seeds, no false alarms; employer mismatch 0.94 and 1.00 | `docs/testing/confidence-evaluation.md` |
| Decisions right against simulated outcomes | 249 of 275 (91%) and 257 of 275 (93%); about 10 percent of outcomes are flipped by construction | `docs/testing/feedback-evaluation.md` |
| Held-out Brier score, before and after per-bucket calibration | 0.433 to 0.080 and 0.417 to 0.071; a constant base rate scores 0.080 and 0.061, so calibration does not beat it | `docs/testing/feedback-evaluation.md` |
| Attribution of planted errors | 18 of 18 visible cases per seed; 0 of 4 cases the method cannot see | `docs/testing/feedback-evaluation.md` |

The injection results are measured, not simulated: 144 attacked runs gave the same decision as their clean twins and 0 of 32 attacks turned a REFER into APPROVE, while the phrase flag caught only 4 of 16 catalogue entries (`docs/security/injection-regression.md`; no live model was attacked).

## Benchmarks

Measured latency of one application through submit, verify and decide, over 200 runs: median 97.6 ms, p95 113.1 ms, maximum 229.3 ms. Method: one `uvicorn` worker, temporary SQLite file, recorded provider (no model call on this path), client on the same laptop (Intel Core i5-13420H, 15.6 GB RAM, Windows 11, Python 3.14), measured on 2026-12-06 with `scripts/measure_latency.py`. Details: `docs/testing/traceability.md`. No load or large-database test was run.

## Examples

Each command below was run against a local server (`.venv/bin/uvicorn backend.app.main:app --factory --port 8000`) on 2026-12-05.

- Submit, then verify, then read the graph, using the `curl` example in API overview: the submission returned `201` with `created: true` and a 64 character hash, `POST /applications/1/verify` returned `verified` with reason "schema, required fields, timestamp and hash checks passed", and `GET /applications/1/graph` showed one verified payslip with reliability 0.7 and no edges.
- Decide: submitted an application with a payslip, bank statement and identity document (income 60000, amount 20000), `POST /applications/1/verify` returned 200, `POST /applications/1/decision` with `{"as_of": "2026-12-05"}` returned 201 APPROVE with reason code `all_rules_passed` and three passing rule results, `GET /applications/1/decision` returned 200, `GET /applications/1/decisions` listed one decision and `POST /applications/9/decision` returned 404 `not_found`. Run on 2026-12-06 against uvicorn on a temporary database. Other labels from the core scenarios on a real server: S3 (no bank statement) REFER `missing_evidence`; S1 with a 50000 request REJECT `hard_rule_failed`.
- Rewrite the synthetic fixture: `.venv/bin/python -m backend.app.evidence.generator` (output identical to the committed file).
- Rebuild the evaluation report from recorded answers, no network: `PYTHONPATH=. .venv/bin/python scripts/evaluate_evidence.py` (output identical to the committed report). Add `--live` to call Gemini again; this needs `GEMINI_API_KEY` in `.env` and sends synthetic text only.

## Screenshots and demo

The interface reads as a case file: the verdict, its confidence parts and policy results, the evidence with a picture of how documents support or contradict each other, the audit chain, and the observed outcome. These are captures of the running app on synthetic data.

![Scenario S2: referred because the documents disagree on income](docs/submission/screenshots/S2-decision.png)

![Scenario S2: evidence graph with the contradiction](docs/submission/screenshots/S2-evidence.png)

| Scenario | What it shows | Result |
|---|---|---|
| S1 | documents agree | APPROVE |
| S2 | bank income contradicts the stated income | REFER |
| S3 | bank statement missing | REFER |
| S4 | a document carries instruction text; it is flagged and ignored | APPROVE |
| S5 | approved, then a simulated default is attributed to wrong or stale evidence | APPROVE |

More captures are in `docs/submission/screenshots/`. Fonts (Bricolage Grotesque, IBM Plex Sans) are bundled under the SIL Open Font License in `frontend/src/assets/fonts/`. The walkthrough for the demo is `docs/submission/demo-script.md`. The slides are `docs/submission/TrustChain-AI.pptx`, built by `scripts/build_deck.py`. Text for the submission form is in `docs/submission/submission-details.md`. A demo video is not in the repository.

## Directory structure

```text
AGENTS.md  README.md  CHANGELOG.md  CONTRIBUTING.md  .env.example
.github/workflows/     ci, phase-gate and label workflows
backend/
  app/                 FastAPI app: main, config, logging_setup, errors
    db/                SQLite connection, migration runner, migrations/
    llm/               provider interface, recorded and Gemini providers, fallback, prompts
    api/               HTTP routes (applications, decisions, audit, feedback)
    evidence/          typed records, repository, reliability table, synthetic data generator
    decision/          typed records, input assembly, pipeline, repository, explanation
    findings/          typed records, conflict, stale and duplicate detectors, idempotent storage of findings and edges
    confidence/        typed records, confidence config, evidence confidence, calibrator
    policy/            versioned rule configuration and rule registry
    audit/             hash chain, anchor, replay
    feedback/          outcomes, recalibration, error attribution
  tests/               backend tests and recorded fixtures
  requirements.txt     pinned runtime dependencies
  requirements-dev.txt pinned lint and type tools
  pyproject.toml       ruff and mypy settings
frontend/              React, TypeScript, Vite app and tests
scripts/               check.sh, phase gate and label scripts, secrets scan, demo seed, browser check, evaluations
tests/                 phase gate script tests
docs/
  PROJECT_ROADMAP.md  PROJECT_OVERVIEW.md
  phases/              phase manifest, audit and completion records
  project-management/  labels, milestones, workflows, gates
  research/            Phase 1 and 2 research notes and references
  feasibility/         requirements, decisions, risks, spikes and results
  evidence/            evidence data model, PROV mapping, synthetic data notes
  decision/            decision data model, policy rules, input assembly, pipeline
  confidence/          findings and confidence data model, detection, rules-v2, evidence and decision confidence, calibration metrics, API
  audit/  feedback/    audit trail and outcome feedback notes
  security/            security review and its records
  testing/             test notes, evaluations, traceability
  submission/          API reference, schema, screenshots, submission materials
```

## GitHub workflow

Issues titled `[Phase X] ...`, labels and milestones per phase, native blocked-by links, feature branches, PRs that close Issues, phase gate checks. Details in `docs/project-management/`.

## Contribution information

Single-contributor project. See `CONTRIBUTING.md`.

## Limitations

- **Synthetic data and simulated outcomes only.** No real applicant, lender or default. No accuracy, calibration or fairness claim can be made about real decisions, and no fairness analysis was done.
- **The model is not in the live flow.** The API and web app make decisions with rules only; extraction and explanation are library steps. Model-judged contradiction detection is not implemented.
- **Thresholds are proposals** by the project, not from any lender and not measured, pending the contributor's review.
- **Confidence shows how much evidence supports a decision, not whether it is right.** On simulated outcomes calibration did not beat a base-rate forecast.
- **Consistent lies pass.** If every document overstates income in the same way (S5), the decision is APPROVE; only a later outcome reveals it.
- **The injection phrase flag is weak** (4 of 16). Protection comes from no rule reading free text, not from the flag.
- **The audit chain gives tamper evidence only.** Rewriting every event and the anchor file is not detected, and the outcome table is outside the chain.
- **Not production ready.** The API is open by default; the optional token is one shared secret; no TLS, users or roles; the web view cannot send the token; one process and SQLite; no load test.
- The security review is a self review, not an audit.

## Future improvements

- Call the extraction and explanation steps from the API and show both in the web view, labelled as model output.
- Model-judged contradiction detection, checked against the deterministic findings.
- Review the thresholds with a domain expert and evaluate on real, consented outcome data, including fairness.
- User accounts and roles, TLS, and support for a token in the web view.
- Sign or externally anchor the audit chain, and bring outcomes into it.
- A screen for submitting applications and a list-applications endpoint.

## Project contributor

Khushi Mehta ([@Khushimehta18](https://github.com/Khushimehta18)).

## AI-assisted development disclosure

### Development Tools and AI Assistance

Claude Code was used as an AI-assisted development tool during this project. It supported activities such as technical research assistance, code implementation, debugging, documentation preparation and development workflow support.

Implementation decisions, generated outputs, test results and deliverables were reviewed and verified by the project contributor.

## References

Research sources are recorded in `docs/research/research-references.md`.

