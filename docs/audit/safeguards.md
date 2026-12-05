# Audit Safeguards

Added in Issue #150 (`backend/tests/test_audit_safeguards.py`, 10 tests; `verify_events` in `backend/app/audit/chain.py`). Risk K8 in `docs/feasibility/risks.md`: a hash chain is read as proof of correct decisions. FR6: evidence text is data. AGENTS.md: no private chain-of-thought, no secrets. **The chain gives tamper evidence only.**

## Tampering (measured by tests: 30 synthetic applications, seed 20261205: the 5 core scenarios plus 25 generated; each tampering applied to each trace with the triggers dropped)
| Tampering | Detected | By |
|---|---|---|
| a payload edited | 30 of 30 | `verify_chain` |
| a middle event deleted | 30 of 30 | `verify_chain` |
| events reordered (ids) | 30 of 30 | `verify_chain` |
| a record hash overwritten | 30 of 30 | `verify_chain` |
| the newest events removed, with the anchor | 30 of 30 | `verify_with_anchor` (`tail_truncated`) |
| the newest events removed, chain alone | 0 of 30 (the chain still verifies) | stated limit from spike 2 |
| an export edited (payload, stage, linked decision), swapped events | detected | `verify_events`, offline |
| every event and the anchor rewritten with recomputed hashes | **not detected** | stated limit, asserted by a test |

`verify_events` checks events from an export on their own (hashes, increasing sequence, links between adjacent sequence numbers). It cannot see events removed at the ends or in gaps of an export; compare the export head with the anchor or an earlier copy for that.

## What the trace holds
- 60 of the 305 applications of the fixture set (5 core scenarios plus 300 generated, seed 20261205; the others carry no injected sentence) have an injected twin. For each, the traces of the application and its clean twin are identical except for hashes that cover the text (`content_hash`, `input_hash`).
- Injection sentences added to every document of the five core scenarios change no payload beyond those hashes.
- Model interpretations with income 999999 and a self-reported confidence of 1.0 stored for every document change no payload (30 applications).
- No payload contains the free text of any document, an employer name from document content, a key such as `free_text`, `content`, `summary`, `reasoning`, `chain_of_thought`, `prompt`, `response` or `api_key`, or a string shaped like a Gemini key (all events of 30 applications).
- The audit modules do not import the model layer or read interpretations; `replay.py` reads the stored text once, to recompute the content hash it compares, and stores nothing.

## Wording
A test scans `docs/audit/*.md` and the README lines about the audit trail for overclaiming words (a list kept in the test), and for the sentence in `hash-chain.md` that the chain does not show a decision was right.

## Limits of the tests
- The tampering is done with SQL on a copy of the database, not on a raw file; page-level edits are not exercised.
- Thirty traces per kind, one seed; the full two-seed rates are Issue #151.
- Concurrent writers, a crash between commit and anchor write beyond `anchor_behind`, and a read-only file system are not tested.
- Whole-chain-plus-anchor rewrite is not detectable by design; deleting the anchor starts a new one.
