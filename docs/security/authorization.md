# Authorization: optional API token

Issue #208 (Phase 10). Code: `backend/app/api/auth.py`, wired in `backend/app/main.py`. Tests: `backend/tests/test_api_token.py` (8 tests).

## Behavior
- `API_TOKEN` unset or empty: the API is open, as in earlier phases. This is the default, and the README says so.
- `API_TOKEN` set (at least 16 characters, checked at startup): every route except `GET /health` needs `Authorization: Bearer <token>`; otherwise 401 `{"error": {"code": "unauthorized", ...}}`. This is stricter than the Issue text (writes, audit and feedback only), because reading applications, evidence and decisions also exposes data.
- The comparison uses `hmac.compare_digest` on bytes. The token is a `SecretStr`, absent from `repr`, JSON dumps, logs and responses (tested).
- `/docs` and `/openapi.json` stay open; they describe the API shape and hold no data.
- The frontend does not hold the token. A built page would expose it. In development, put `API_TOKEN=...` in `frontend/.env.local` (no `VITE_` prefix): the Vite dev proxy adds the header on the server side. `scripts/seed_demo.py` reads `API_TOKEN` from the environment.

## Measured (2026-12-06, Windows 11, Python 3.14)
- 8 tests passed: all 18 routes return 401 without a token, 8 wrong or malformed credentials are refused, the right token passes for reads and writes, health is open, unset or blank means open, a 5-character token is rejected at startup, the token is not in settings text, responses, the OpenAPI document or the audit export.
- Real uvicorn on port 8771 with a token: no token 401, wrong token 401, right token 200, `/health` 200, and 0 occurrences of the token in the server logs.
- Not tested live: the Vite proxy adding the header (the config builds and the 31 frontend tests pass, but no browser or proxy request was made).

## Limits
One shared secret: no users, roles, expiry or rotation, and no audit of who called (the audit trail records reads but not callers). The token travels in clear text unless the server runs behind TLS. Failed attempts are not rate limited here (Issue #209). Anyone who has the token can write evidence, decisions and outcomes. This does not make the system suitable for real customer data.
