# Frontend and dependency security

Issue #211 (Phase 10). Tests: `frontend/src/security.test.ts` (4 tests). Policy: `frontend/src/csp.ts`, added to the built page by `frontend/vite.config.ts`.

## Frontend
- **No raw HTML or dynamic code.** The test reads every non-test file under `frontend/src` and fails if one contains `dangerouslySetInnerHTML`, `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval(`, `new Function`, `srcdoc` or `createContextualFragment`. Result: none found. Evidence text is rendered as React text; the injected-markup test from Phase 9 (`EvidenceGraph.test.tsx`) still applies.
- **Content security policy** in a meta tag of the built `index.html` (not in the dev server, which needs inline scripts): `default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self' [API origin]; base-uri 'none'; form-action 'self'`. The built page has one external module script and no inline script or style, so the policy fits it. If `VITE_API_BASE` is set, only its origin is added to `connect-src`; a malformed value fails the build.
- `frame-ancestors` (clickjacking protection) cannot be set in a meta tag. The server that hosts the built files should send `Content-Security-Policy: frame-ancestors 'none'` and `X-Content-Type-Options: nosniff` as headers. Nothing in this repository serves the built page, so no header is set here.
- The API token is not in the frontend (`docs/security/authorization.md`).

## Dependency audits (measured 2026-12-06)
| Check | Tool and version | Result |
|---|---|---|
| Frontend, all dependencies | `npm audit` (npm 11.17.0, Node 24.19.0) against the committed `package-lock.json` | found 0 vulnerabilities |
| Frontend, production only | `npm audit --omit=dev` | found 0 vulnerabilities |
| Backend, pinned requirements | `uvx pip-audit -r backend/requirements-dev.txt --no-deps --disable-pip` (pip-audit 2.10.1) | no known vulnerabilities |
| Backend, installed set including transitive packages (42 packages from `pip freeze` of the project `.venv`, Python 3.14) | same | no known vulnerabilities |

The pins are in `backend/requirements.txt` and `frontend/package.json`; the lock file fixes frontend versions. Python packages are pinned by version but not by hash, which pip-audit warns about.

## Limits
These audits compare versions with public advisory databases on one day; they say nothing about unknown flaws, malicious packages or the source of each package. The audits are not run in CI (the advisory data changes daily, so a green build could turn red without a code change); rerun them before release. The CSP was checked on the built HTML and by unit test only: no browser loaded the page, so a violation in a real browser has not been looked for. Subresource integrity, a `Permissions-Policy`, and a review of the licences of dependencies are not done.
