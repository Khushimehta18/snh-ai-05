# Audit Trail Tests

Run on 2026-12-06 with `./scripts/check.sh` (Python 3.14.8, Linux). Result: 17 gate tests, 375 backend tests (89 of them in the audit files below) and 4 frontend tests passed; ruff, mypy, frontend lint and build reported no problems (measured). No test uses the network or a key.

| Backend test file | Tests | What it covers |
|---|---|---|
| `test_audit_model.py` | 7 | migration 0006 constraints, genesis rule, unique sequence and hashes, append-only triggers, typed records |
| `test_audit_chain.py` | 16 | canonical form, hash, append, head, edit, delete, reorder and link tampering, known limit of tail removal |
| `test_audit_anchor.py` | 18 | anchor write and read, status values, truncation, atomic write, forward-only refresh and conflicts |
| `test_audit_stages.py` | 12 | five stage events per decision, same transaction, model-call events, no text in payloads |
| `test_audit_replay.py` | 10 | S1 to S5 under both rules versions, 60 generated applications, changed evidence, unknown version |
| `test_audit_api.py` | 16 | trace, export schema, verify, tampering reports, 404 shape, read logging, failure to log |
| `test_audit_safeguards.py` | 10 | tamper matrix over 30 traces, offline export check, injected twins, content and wording checks |

Other tests changed for this phase: `test_calibrator.py` gained a round-trip test for the serialised confidence record; the Phase 5 and 6 decision tests were not changed.

The evaluation over two seeds is in `audit-evaluation.md`, produced by `scripts/evaluate_audit.py` (measured; rerunning gave an identical report apart from timings).

Not tested: concurrent writers, a crash between commit and anchor write, page-level file edits, a rewrite of the whole chain plus the anchor, authentication, large databases. The evaluation script has no unit test.
