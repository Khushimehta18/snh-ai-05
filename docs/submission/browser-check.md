# Real browser check

Issue #225 (Phase 11). Measured on 2026-12-08, Windows 11, Microsoft Edge 158.0.4370.61 (headless), built frontend served by `vite preview` (so the content security policy applies), real `uvicorn` on port 8000 with a temporary database, seeded by `scripts/seed_demo.py`. All data is synthetic and all outcomes are simulated.

## How to repeat
```
python -m scripts.seed_demo http://127.0.0.1:8000 > seed.json
cd frontend && npm run build && npx vite preview --port 4173 --host 127.0.0.1
uv run --no-project --with playwright python scripts/browser_check.py http://127.0.0.1:4173 seed.json docs/submission/screenshots
```
Playwright is run on demand and is not a project dependency. It uses the installed Edge (pass `chrome` as a fourth argument for Chrome).

## Result
| Scenario | Decision | Sections rendered | CSP violations |
|---|---|---|---|
| S1 | APPROVE | 4 of 4 | none |
| S2 | REFER | 4 of 4 | none |
| S3 | REFER | 4 of 4 | none |
| S4 | APPROVE | 4 of 4 | none |
| S5 | APPROVE | 4 of 4 | none |

Console messages: S2, S3 and S4 log a 404 for `/decisions/{id}/outcome`. This is the API's answer for a pending outcome and the page shows "Pending". S1 logs one 404 that the response listener did not capture; the likely cause is the missing `favicon.ico`, which was not confirmed. S5 logs nothing. No script error appeared. The 10 frontend end-to-end tests also passed against the same server.

## Found and fixed
`seed_demo.py` added S2's `contradicts` edge by hand, so the graph credited it to the script. The decision run creates that edge itself; the manual step was removed and the edge is now shown as created by `system:detect-v1`.

## Screenshots (`screenshots/`)
`00-start.png`, `S1-decision.png`, `S2-decision.png`, `S2-evidence.png`, `S2-audit.png`, `S2-full.png`, `S3-decision.png`, `S4-evidence.png`, `S5-outcome.png`.

## Not checked
Other browsers, mobile widths, keyboard and screen reader use, contrast, a hosted deployment, and a server with `API_TOKEN` set behind the proxy.
