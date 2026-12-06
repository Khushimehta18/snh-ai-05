# Input validation

Issue #207 (Phase 10). Tests: `backend/tests/test_api_validation.py` (12 tests, about 300 invalid requests including subtests, run with `raise_server_exceptions=False` so a crash shows as a 500 response). Limits live in `backend/app/api/params.py`.

## Rules now in force
- Every error answers `{"error": {"code", "message", "details"}}` (400, 404, 405, 409, 413 or 422), never a 500.
- Path ids are integers from 1 to 2^63 - 1 (`PathId`); body ids for edges have the same bounds.
- Request bodies over 1 MiB are rejected with 413 (`BodyLimitMiddleware`, by Content-Length and by counting bytes as they arrive).
- Document `content` may nest at most 12 levels, counted without recursion.
- `stated_income` and `requested_amount` are strict numbers greater than 0: a string such as `"60000"` or a boolean is rejected.
- `corrections.true_income` must be greater than 0.
- Unknown fields are rejected on every body model (`extra="forbid"`, already in place).

## Bugs the tests found (all fixed in this PR)
| Input | Before | Now |
|---|---|---|
| id `99999999999999999999` on any `/applications/{id}` or `/decisions/{id}` route | 500 (integer overflow in SQLite) | 422 |
| `POST /decisions/0/outcome` or `/decisions/-5/outcome` | 500 (model validation error not caught) | 422 |
| document content nested 5000 levels | 500 (recursion in hashing) | 422 |
| a 3 MiB document | stored (201) | 413 |
| `requested_amount: true`, `stated_income: "60000"` | accepted and coerced | 422 |
| `corrections.true_income: -5` | accepted | 422 |

## Measured result (2026-12-06, Windows 11, Python 3.14)
12 new tests passed; the full backend suite is 482 tests, all passing; ruff and mypy clean. Before the fixes the new tests had 17 failing subtests.

## Limits
Free text is capped at 20,000 characters and documents at 20 per application, but the number of applications, requests per second and database size are not limited here (rate limiting is Issue #209). The body limit was tested with Content-Length requests only, not with chunked uploads. Unicode normalization, control characters in free text and path traversal in configuration paths are not tested. Query parameters are ignored by the routes.
