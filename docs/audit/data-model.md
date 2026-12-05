# Audit Data Model

Added in Issue #143 (migration `backend/app/db/migrations/0006_audit_event.sql`, `backend/app/audit/models.py`). Requirement FR12 in `docs/feasibility/requirements.md`; decision D3 in `docs/feasibility/technology-decisions.md`.

## What an event is
One append-only row per pipeline stage of a decision run (and per model call and per read of the trail). The stages are `evidence_assembled`, `findings`, `rules`, `confidence`, `decision`, `model_call` and `read`. The payload is a JSON object of ids, versions, hashes and numbers. It never holds evidence free text, model output text or any private reasoning; what each stage records is defined with the recording in Issue #146.

| Column | Meaning |
|---|---|
| `sequence` | position in the chain, from 1, unique |
| `application_id`, `decision_id` | what the event is about, either may be null |
| `stage`, `payload` | the stage and its structured facts |
| `payload_hash` | SHA-256 of the canonical payload |
| `previous_hash` | the `record_hash` of the event before; the first event uses 64 zeros (`GENESIS_HASH`) |
| `record_hash` | SHA-256 binding the previous hash, the payload hash, the stage and the sequence |

The table has database constraints only: hash columns are 64 characters, `sequence`, `previous_hash` and `record_hash` are unique (so the chain cannot fork), the first event must follow the genesis value, and update and delete are blocked by triggers. Computing and checking the hashes is Issue #144.

## Limits
- Triggers stop normal SQL edits; someone with file access can drop them. Detection of such tampering is what the chain (Issue #144) and the external head hash (Issue #145) are for.
- A hash chain shows that events were changed, removed or reordered. It does not show that a decision was right, and it does not defend against someone who can rewrite the whole chain and the external head hash.
