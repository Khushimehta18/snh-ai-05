# Audit API

Added in Issue #148 (`backend/app/api/audit.py`). Requirement FR13: a machine-readable JSON export of one decision's trace. The chain gives tamper evidence only (`hash-chain.md`).

| Endpoint | Returns |
|---|---|
| `GET /decisions/{id}/audit` | the decision's events in chain order (sequence, stage, payload, hashes, application and decision ids, time) |
| `GET /decisions/{id}/audit/export` | schema `audit-export-v1`: the head (sequence and hash of the newest event of the whole chain), the chain check, the decision, its confidence record, the application's findings for the decision's as-of date and the decision's events |
| `GET /audit/verify` | `ok`, the chain check (`checked`, first broken sequence and reason) and the anchor check (`status`, database and anchor sequence) |

An unknown decision returns 404 `not_found` in the common error shape; a non-numeric id returns 422. The export model `AuditExport` validates the exported JSON; `calibrated` on the confidence record is computed and accepted back on input so the export reads back.

A reader can check an export by recomputing the payload hashes, comparing the head with the anchor file `<DATABASE_PATH>.audit-head` (or `AUDIT_HEAD_PATH`) or with an earlier copy, and calling `/audit/verify`. The export never contains evidence free text, document content, model text or explanations (a test adds a marker and an injection sentence to every document and finds neither).

## Run against a real server (uvicorn, temporary database, 2026-12-06, measured)
Submit and verify an application whose payslip income is 60000 and bank income 31000, then decide: REFER `unresolved_conflict`. Then:
- trace: five events, sequences 1 to 5, stages `evidence_assembled`, `findings`, `rules`, `confidence`, `decision`;
- export: `audit-export-v1`, head sequence 5, chain ok, five events, and the head equals the anchor file;
- verify: `ok` true, anchor `ok`;
- after editing the payload of sequence 3 in the database file (triggers dropped): `ok` false, first broken sequence 3, `payload_changed`;
- after deleting sequences 4 and 5 as well: chain ok for the remaining events but anchor `tail_truncated` (database 3, anchor 5);
- unknown decision: 404 `not_found`.

## Limits
- Reads do not yet add events to the chain; that is Issue #149.
- `/audit/verify` walks the whole chain on every call, which is fine for a demo and not for a large database.
- Verification is only as strong as the anchor: rewriting both database and anchor file is not detected.
- No authentication (as for every endpoint in this project).
