# Foundation Tests

Run on 2026-12-05 with `./scripts/check.sh` from a freshly created `.venv` and a clean `npm ci` (Python 3.14.8, Node v26.12.0, npm 11.20.0, Linux). All results below were observed in that run (measured).

| Suite | Command | Tests | Result |
|---|---|---|---|
| Phase gate scripts | `python3 -I -m unittest discover -s tests` | 17 | all passed |
| Backend | `.venv/bin/python -W ignore -m unittest discover -s backend/tests -t .` | 36 | all passed |
| Frontend | `cd frontend && npm test` | 4 | all passed |
| Backend lint | `ruff check --config backend/pyproject.toml backend` | not applicable | no findings |
| Backend types | `mypy --config-file backend/pyproject.toml` | not applicable | no issues in 19 source files |
| Frontend lint and build | `npm run lint`, `npm run build` | not applicable | no findings, build succeeded |

## What the backend tests cover
- App: health response, structured 422 validation errors, application errors, 404 and 405 in the common error shape, unhandled errors hide detail, settings defaults and validation, secrets absent from repr and logs.
- Database: migrations apply once, failed migration rolls back and raises, missing or duplicate migrations rejected, append-only triggers block UPDATE and DELETE.
- LLM: recorded provider output and errors, Gemini provider success, retry with backoff on 503 and 504, giving up after three attempts, no retry on other errors, schema validation of output, fallback to recorded output with the reason recorded, factory defaults, no network use by the recorded provider. The Gemini provider is tested with a fake client; no test uses the network or a key.

## CI
The `ci` workflow runs the same steps as `scripts/check.sh` on pull requests and pushes to `main` (Python 3.14 and Node 26). A deliberately failing backend test made `ci` fail at that test (run 47418675821, Issue #63), which confirms failures are caught.

## Not covered
- The React page was not rendered in a browser; its tests use a mocked `fetch`.
- Live provider calls are checked by hand outside CI and are described in `docs/feasibility/spike-results.md`.
- No test covers evidence, decision, confidence or audit behaviour; those phases do not exist yet.
- Test counts and results change with every PR; this file records the Issue #65 run only.
