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

## External head hash (Issue #145, `backend/app/audit/anchor.py`)
The chain alone cannot see the newest events removed (spike 2). After each committed append the head (sequence and record hash) is written to a separate file: `AUDIT_HEAD_PATH`, or `<DATABASE_PATH>.audit-head` when empty; an in-memory database has none. The file is replaced atomically (temporary file, fsync, rename) and is written after the commit, never inside the transaction, so a rolled back append leaves it unchanged.

`verify_with_anchor` compares the file with the database:

| Status | Meaning | ok |
|---|---|---|
| `ok` | same sequence and hash (or nothing chained yet and no file) | yes |
| `tail_truncated` | the database ends before the anchor: newest events removed | no |
| `head_mismatch` | same sequence but a different hash, or the anchor does not belong to this chain | no |
| `anchor_behind` | the database has events the anchor does not know (for example a crash between commit and write); not trusted until the anchor is refreshed | no |
| `anchor_missing`, `anchor_unreadable` | unverified; never reported as ok | no |

Unit tests (temporary directory, triggers dropped): deleting the newest event, several newest events, rewriting the newest record hash, a missing or garbage file, a rolled back append. Limits: someone who can rewrite both the database and the file is not detected, and a file on the same disk is only as safe as that disk, so keep a copy elsewhere when it matters (the JSON export of Issue #148 prints the head). A crash between the commit and the anchor write and a read-only file system are not tested beyond the `anchor_behind` case. Request threads that race are handled by a lock and tested (found in Phase 11: updates were lost, mostly on Windows); several processes sharing one anchor are not covered, and a verification that runs between another request's commit and its anchor write can still report `anchor_behind` for a moment.

## The anchor never moves backwards or sideways (found in Issue #149)
Writing the current head over the anchor would hide removed events: delete the newest events, let the next read or decision append a new one, refresh the anchor, and the chain verifies. `refresh_anchor` therefore only moves the anchor forward along the same chain. It leaves the file as it is and raises `AnchorConflict` (logged by `refresh_after_commit`, which does not raise) when the file is ahead of the database, holds another hash at the same sequence, does not match the chain at its own sequence, or cannot be read. Verification then keeps reporting `tail_truncated`, `head_mismatch` or `anchor_unreadable`. Deleting the anchor file is how an operator deliberately starts a new anchor; until the next write verification reports `anchor_missing`. This also covers decisions made after a truncation (the refresh in #146 had the same flaw before this fix).

## Concurrent writers (Issue #205)
`append_event` opens a `BEGIN IMMEDIATE` transaction when none is open, so the write lock is held before the head is read, and connections wait up to 30 seconds for the lock. Before this, two parallel audit reads could read the same head and the second failed with `UNIQUE constraint failed: audit_event.previous_hash` (a 500, found in the Phase 9 end to end run). Tested with 8 threads of 15 appends each and with 8 threads of parallel `/audit/verify` calls. Not tested: several processes, network file systems, lock waits longer than 30 seconds.
