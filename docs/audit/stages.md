# Audit Stages

Added in Issue #146 (`backend/app/audit/stages.py`, `backend/app/audit/model_calls.py`, `backend/app/decision/run.py`). Requirements FR12 and FR18. Events are chained as described in `hash-chain.md`.

## A decision run
`run_decision` appends five events in the same transaction as the decision, findings and confidence record, so all of it is stored or none of it (a test makes the last step fail and finds no decision, no events and an unchanged anchor). The anchor file is refreshed after the commit; if that write fails it is logged and verification reports `anchor_behind` until the next write.

| Stage | Payload fields (ids, versions, hashes and numbers only) |
|---|---|
| `evidence_assembled` | as-of date, stated income, requested amount, used evidence (id, document type, content hash), excluded evidence with status, missing documents, `input_hash` (hash of the decision snapshot) |
| `findings` | detector versions, the thresholds used (income tolerance, document age limit), whether the rules act on findings, each finding (kind, severity, evidence ids) |
| `rules` | rules version and every rule result (rule id, rule version, outcome, inputs) |
| `confidence` | formula and calibrator versions, evidence and decision confidence, the four components, bucket, prior and the bucket counts used |
| `decision` | label, reason code, rules version, as-of date |

Findings are detected with the v2 thresholds for every decision, so a `rules-v1` decision records findings it did not act on (`acted_on_by_rules` false).

## Model calls
Each extraction (`evidence/extract.py`) and explanation (`decision/explain.py`) adds a `model_call` event: task, provider, model, prompt version, fell-back flag, evidence id and `error_type`. A success is stored in the same transaction as the interpretation or explanation row; a failure records the exception class name only. Extraction events carry the application id and no decision id.

## What is never recorded
Evidence free text, document content (only content hashes), the text sent to a model, a model's answer or summary, error messages, and any private reasoning. A test adds a marker string and an injection sentence to every document and finds neither in any payload. A model's self-reported confidence is not an input to anything and is not recorded.

## Limits
- Only runs made through `run_decision` and the two model-call paths are recorded; evidence submission and verification are not audit events (their own tables are append-only and carry hashes).
- Extraction and explanation are not exposed by the API, so their events appear only when those functions are used.
- Concurrent writers: `append_event` takes the write lock before reading the head (Issue #205), so parallel appends queue instead of failing; tested with 8 threads on a file database. The unique constraints still prevent a fork.

## Feedback stages (Issue #166, migration `0008`)
`audit_event.stage` is a CHECK, which SQLite cannot alter, so migration `0008` rebuilds the table with three more stages: `outcome`, `attribution` and `recalibration`. Rows are copied unchanged (ids, sequences, payloads and all three hashes); no hash depends on the table, so the chain verifies the same before and after. A test applies `0008` to a database that already holds decisions and a read event and compares every event field and the chain result. Builders are in `backend/app/audit/feedback_events.py`; they are written by the ingestion Issues (#167 to #170), not by this one.

| Stage | Holds |
|---|---|
| `outcome` | outcome id, observed result, reporter, simulated flag, SHA-256 of the note (never the note), decision label, whether the decision was correct, the outcome id it replaces |
| `attribution` | attribution id, outcome id, primary and secondary cause, method version, hash of the evidence JSON |
| `recalibration` | outcome id, bucket, bucket counts before and after, calibrator version |

None of them holds free text, model text or reasoning. Limit: the rebuild is one transaction inside the migration runner; a crash mid-migration rolls back (tested by SQLite semantics, not by a crash test here).
