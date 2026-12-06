# Frontend tests (Phase 9)

## Unit and component tests (measured, 2026-12-06)
`cd frontend && npm run lint && npm run build && npm test` with Node v24.19.0 on Windows 11: lint and build clean, 31 tests passed and 10 end-to-end tests skipped (they need a live backend). The tests use stubbed `fetch` and cover: the API client (errors, malformed bodies, timeouts, shared in-flight requests), the selector, the decision detail, the evidence graph (including injected markup rendered as text), the audit trail (ordered, verified and failed states) and the outcome panel (right, wrong, pending, error).

## End to end on a real server (measured, 2026-12-06)
Method: `uvicorn backend.app.main:app --port 8769` with a temporary database (Python 3.14, packages from `backend/requirements.txt`, recorded LLM provider), `python -m scripts.seed_demo http://127.0.0.1:8769` seeded S1 to S5 through the API, then `VITE_API_BASE=http://127.0.0.1:8769 VITE_E2E_SEED=<seed output> npm test -- e2e` rendered the four views for each scenario in jsdom with real HTTP calls (no browser).

Result: 10 of 10 tests passed. Decisions were S1 APPROVE, S2 REFER, S3 REFER, S4 APPROVE, S5 APPROVE. S2 showed a `contradicts` edge and an `income_mismatch` finding, S3 listed `bank_statement` as missing, S4 showed the flagged payslip text as text, S1 showed a right simulated outcome and S5 a wrong one attributed to `evidence_wrong_or_stale`. After the run `/audit/verify` reported the chain ok at 72 events with the anchor matching.

## Finding from the first run
With the trace and the chain check requested at the same moment, the backend answered some requests with a 500 (`could not log the read: UNIQUE constraint failed: audit_event.previous_hash`), because every audit read appends an event and two writers collided. This is the concurrent-writers gap already listed in the Phase 8 record. It was not changed here (Phase 9 adds no backend behavior). The frontend now requests the chain check only after the trace has loaded and shares identical in-flight requests. After that change the same run passed.

## Not tested
A real browser, layout and accessibility checks, authentication, large audit trails, concurrent users.
