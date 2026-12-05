# Audit API

Added in Issue #148 (`backend/app/api/audit.py`). Requirement FR13: a machine-readable JSON export of one decision's trace. The chain gives tamper evidence only (`hash-chain.md`).

| Endpoint | Returns |
|---|---|
| `GET /decisions/{id}/audit` | the decision's events in chain order (sequence, stage, payload, hashes, application and decision ids, time) |
| `GET /decisions/{id}/audit/export` | schema `audit-export-v1`: the head (sequence and hash of the newest event of the whole chain), the chain check, the decision, its confidence record, the application's findings for the decision's as-of date and the decision's events |
| `GET /audit/verify` | `ok`, the chain check (`checked`, first broken sequence and reason) and the anchor check (`status`, database and anchor sequence) |

An unknown decision returns 404 `not_found` in the common error shape; a non-numeric id returns 422. The export model `AuditExport` validates the exported JSON; `calibrated` on the confidence record is computed and accepted back on input so the export reads back.

A reader can check an export by recomputing the payload hashes, comparing the head with the anchor file `<DATABASE_PATH>.audit-head` (or `AUDIT_HEAD_PATH`) or with an earlier copy, and calling `/audit/verify`. The export never contains evidence free text, document content, model text or explanations (a test adds a marker and an injection sentence to every document and finds neither).

## Run against a real server (uvicorn, temporary database, 2026-12-06, measured with the Issue #148 version; the read events were added by #149 and are covered by tests)
Submit and verify an application whose payslip income is 60000 and bank income 31000, then decide: REFER `unresolved_conflict`. Then:
- trace: five stage events (sequences 1 to 5) and, with read logging added afterwards, its own read event as sequence 6;
- export: `audit-export-v1`, chain ok, and the head equals the anchor file;
- verify: `ok` true, anchor `ok`;
- after editing the payload of sequence 3 in the database file (triggers dropped): `ok` false, first broken sequence 3, `payload_changed`;
- after deleting the newest events as well: the chain is ok for the remaining events but the anchor reports `tail_truncated`;
- unknown decision: 404 `not_found`.

## Read logging (Issue #149, FR14)
Every trace read, export and verification adds a `read` event to the chain and commits it before the answer is built, then refreshes the anchor. The payload is only `{kind, decision_id, outcome}` (`trace`, `export` or `verify`; `ok` or `not_found`); no returned content, no personal data. A read of an unknown decision is logged too (outcome `not_found`, the requested id in the payload, no decision to point at). Logging comes first so the head in the answer is the head the anchor holds, and so a failure to log stops the read with a 500 `storage_error` instead of being skipped. Because of this the trace and export of a decision list the reads made so far, including their own, as its last events, and the endpoints need a writable database and anchor file.

## Limits
- `/audit/verify` walks the whole chain on every call, which is fine for a demo and not for a large database.
- Verification is only as strong as the anchor: rewriting both database and anchor file is not detected.
- No authentication (as for every endpoint in this project).
