# Hash Chain

Added in Issue #144 (`backend/app/audit/chain.py`). Requirement FR12; decision D3 in `docs/feasibility/technology-decisions.md`; spike 2 in `docs/feasibility/spike-results.md`. **The chain gives tamper evidence only. It does not show that a decision was right, and it does not defend against someone who can rewrite the whole chain.**

## Construction
- `payload_hash` = SHA-256 of the canonical payload (sorted keys, no layout whitespace; NaN and non-JSON values are refused).
- `record_hash` = SHA-256 of the canonical record `{previous_hash, payload_hash, stage, sequence, application_id, decision_id}`. The first event uses `GENESIS_HASH` (64 zeros) as its previous hash.
- `append_event` reads the head and inserts the next event inside the caller's transaction and never commits, so an event and the decision it describes are stored together or not at all. Two writers racing for one sequence violate the unique constraints and one rolls back, so the chain does not fork (concurrency itself is not tested).
- `verify_chain` walks the events in sequence order and reports the first break with a reason.

## What is detected (unit tests, triggers dropped to simulate file access)
| Tampering | Result |
|---|---|
| payload edited (even with its payload hash updated) | `payload_changed` at that sequence |
| stage or application link edited | `payload_changed` at that sequence |
| record hash rewritten too | `link_broken` at the next sequence |
| a middle or the first event deleted | `event_missing` at the missing sequence |
| events reordered by id | `order_changed` |
| sequence numbers swapped | detected at the first swapped sequence |

## What is not detected
- Deleting the newest events: the remaining chain still verifies (spike 2). The external head hash of Issue #145 catches this; a test records the current behaviour.
- A rewrite of every event with recomputed hashes, together with the external head hash.
- Anything about whether the recorded decisions were correct.
