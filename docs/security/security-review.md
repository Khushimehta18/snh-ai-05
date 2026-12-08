# Security review

Phase 10, Issue #213. Date 2026-12-06. Scope: the code in this repository at the state after Issues #205 to #212 (backend, frontend, scripts, CI). Method: running the tests listed below, reading the code paths named, and the measurements in the linked records. Numbers are measured unless a row says otherwise. **This is a self review by the project, not an independent audit or a penetration test, and no claim of compliance, certification or fitness for real customer data is made.** All data is synthetic.

## Summary
| Threat | What exists | Evidence | Residual risk |
|---|---|---|---|
| T1 Instructions hidden in evidence text | No code reads evidence text to decide; model output is stored as an interpretation; text is delimited as data; a phrase flag for review | `injection-regression.md`: 144 attacked runs identical to clean twins, 0 attack markers in audit exports, 0 of 32 attacks on a REFER produced APPROVE | The flag missed 12 of 16 catalogue entries and ignores source names. A live model was not tested. A human reviewer can still be misled by text shown to them |
| T2 Tampering with the audit trail | SHA-256 hash chain, head anchor file, replay, offline export check | `docs/audit/safeguards.md`: edits, deletions, reorders and hash overwrites detected 30 of 30; tail removal detected with the anchor, not by the chain alone | Rewriting every event and the anchor with recomputed hashes is not detected. The outcome table is outside the chain. Someone with file access can delete the anchor |
| T3 Concurrent writers corrupting the chain | Write lock taken before the head is read | `test_audit_concurrency`: 8 threads x 15 appends and 8 threads of parallel API reads all succeed, chain and anchor verify | Several processes and network file systems were not tested |
| T4 Secret leakage | `.env` ignored, `SecretStr`, key-shape scan of files and history in CI, no secret in logs or responses | `secrets.md`: 0 findings; 9 tests | Unusual key formats are not found. A secret pasted into evidence text is stored and shown. Other clones and force-pushed history are not scanned |
| T5 Unauthorized access | Optional shared bearer token for every route except `/health`, constant-time comparison | `authorization.md`: 8 tests and a live server check | **The default is an open API.** One shared secret: no users, roles, expiry or rotation, and no TLS here. `/docs` and `/openapi.json` are open |
| T6 Malformed or hostile input | Typed models with `extra="forbid"`, bounded ids, 1 MiB body limit, depth limit, strict numbers | `input-validation.md`: about 300 invalid requests, none a 500; 6 earlier 500 or acceptance bugs found and fixed | Chunked uploads, control characters and Unicode normalization not tested |
| T7 Flooding | Per-client fixed-window limit, off by default | `rate-limiting.md`: 9 tests | Off unless configured. Per process, not shared. Behind a proxy all clients look alike. No load test |
| T8 Cross-site scripting and unsafe frontend | Evidence rendered as text only, no raw HTML or dynamic code in `src` (tested), CSP in the built page | `dependencies.md`: 4 tests; Phase 9 injected-markup test | The built page was loaded in Edge on 2026-12-08 with no CSP violation (`docs/submission/browser-check.md`); no other browser. `frame-ancestors` and other headers must come from the host, which this repository does not provide |
| T9 Vulnerable dependencies | Pinned versions, lock file | `npm audit` 0 vulnerabilities; `pip-audit` none known for pinned and 42 installed packages (2026-12-06) | A point-in-time check against public advisories; not run in CI; Python packages are not hash-pinned |
| T10 SQL injection | Every statement uses placeholders; the only `f"..."` SQL builds a clause from fixed strings (`audit/chain.py`, `list_events`) | Reading all `execute` calls; invalid input tests | No fuzzing of the database layer |
| T11 Model misuse (wrong, invented or hostile output) | The model only extracts fields and drafts explanations; output is schema validated; failures store nothing; a fallback to recorded output | `test_llm`, `test_extract`, `test_decision_explain`, `test_injection_regression` (hostile output stays an interpretation) | Provider data-use terms, outages and live behavior are outside the tests |
| T12 Data exposure through the audit and logs | Audit payloads hold ids, versions, hashes and numbers; logs hold exception types, not evidence text | `test_audit_safeguards`, `test_secret_handling` | The API returns evidence text to any caller who passes authorization (or to anyone when open) |

## Findings fixed during Phase 10
- Concurrent audit reads returned a 500 (#205).
- Ids over 2^63, non-positive ids on the outcome route and deeply nested JSON returned a 500; a 3 MiB document was accepted; booleans and numeric strings were accepted as money; a negative `true_income` was accepted (#207).

## Not covered at all
Real users and real data; encryption at rest (SQLite file and anchor file are plain files); backup and recovery; TLS; CORS (not configured, the frontend uses a same-origin proxy); several server processes; denial of service by expensive requests (a decision run costs far more than the rate limit counts); privacy and fairness of decisions (no fairness claim is made anywhere); supply chain beyond the version audits; a penetration test; a review by a person other than the author.

## Before any real use
Set `API_TOKEN` and run behind TLS; set `RATE_LIMIT_PER_MINUTE` or limit at the proxy; send `frame-ancestors` and `nosniff` headers from the host; keep the database and anchor on protected storage; rerun the dependency audits; review the thresholds and rules, which are proposals; and have the review repeated by someone independent.
