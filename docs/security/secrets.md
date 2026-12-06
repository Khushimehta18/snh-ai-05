# Secrets handling

Issue #206 (Phase 10). Requirement NFR2: no secrets in the repository; configuration through environment variables.

## What exists
- `.env` and `.env.*` are git-ignored; only `.env.example` is tracked and holds names with empty values.
- `GEMINI_API_KEY` is a `SecretStr` in `Settings`, so its text is hidden in `repr`, `str` and JSON dumps. The Gemini provider logs only the exception type name on errors, never the message (`backend/app/llm/gemini.py`, read, not tested against the real library).
- `scripts/scan_secrets.py` scans tracked files and, with `--history`, every added line in every commit, for common key shapes (Google API key, private key block, GitHub token, `sk-` keys, AWS access key id) and for assigned values such as `api_key = "..."`. It checks that `.env` is ignored and untracked and that `.env.example` has no value for a key, secret, token or password name. It never prints the matched text. CI runs it with full history; `scripts/check.sh` runs it too.
- Allowlist: a line containing `scan-secrets: allow`, and an assigned value whose line contains words such as marker, example, placeholder, dummy or fake. Real key shapes are reported even when the line says fake.

## Measured results (2026-12-06, Windows 11, Python 3.14)
- `python -I scripts/scan_secrets.py --history`: 0 possible secrets, 0 configuration problems over tracked files and all commits. One test marker string (`ZEBRA-UNIQUE-SECRET-MARKER` in `test_audit_stages.py`) matched the assigned-secret pattern before the fake-word rule was added; it is not a secret.
- 6 scanner tests (`tests/test_scan_secrets.py`, planted fake keys built from pieces) and 3 backend tests (`backend/tests/test_secret_handling.py`): a fake configured key is absent from the settings text, `/health`, a 404, a validation error, `/audit/verify`, `/openapi.json`, the log output and every audit payload. The log formatter writes only level, logger and message.

## Limits
Pattern matching finds known shapes only; a secret in an unusual format, in an image or in a binary is not found. Git history before a force-push or in other clones is not scanned. A key the user pastes into evidence text would be stored as evidence and shown by the API (evidence is data and is not scrubbed). The audit payloads hold ids, versions, hashes and numbers by design. No secret manager is used.
