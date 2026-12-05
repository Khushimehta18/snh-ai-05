# Evidence Engine Tests

Run on 2026-12-05 with `./scripts/check.sh` (Python 3.14.8, Node v26.12.0, Linux). Result: 17 gate tests, 115 backend tests and 4 frontend tests passed; ruff, mypy, frontend lint and build reported no problems (measured). No test uses the network or a key.

| Backend test file | Tests | What it covers |
|---|---|---|
| `test_evidence_model.py` | 11 | schema constraints, append-only triggers, cross-application edge rule, typed records |
| `test_evidence_repository.py` | 10 | canonical hash, read back with provenance, duplicates, rollback, status history, interpretations, edges |
| `test_generator.py` | 10 | determinism, stored fixture equals fresh output, every planted label occurs, labels match documents |
| `test_ingestion_api.py` | 10 | submission, validation errors, atomic storage, source reuse, 404 and 500 shapes, reliability table |
| `test_untrusted.py` | 8 | phrase flag and its known miss, delimiter escaping, prompt ordering, flag stored at ingestion |
| `test_verify.py` | 13 | each verification rule, history, idempotence, free text ignored, synthetic documents, endpoint |
| `test_extract.py` | 11 | recorded extraction, stored metadata, evidence untouched, injected text, failures, fallback |
| `test_graph_api.py` | 6 | edge storage and rules, graph content, errors |
| `test_app.py`, `test_db.py`, `test_llm.py` | 9, 8, 19 | Phase 3 foundation (see `foundation-tests.md`) |

End to end, a real uvicorn server on a temporary database file (measured): submit the S2 scenario (201), verify (three items verified), store a `contradicts` edge (201), the same edge again (409), read the graph (200 with statuses, reliabilities and the edge).

The evaluation of the injection flag, ingestion and extraction is in `evidence-evaluation.md`, produced by `scripts/evaluate_evidence.py`.

## Not covered
- Concurrent requests or writers, large submissions, and a database that grows large.
- Browser or UI use of the evidence endpoints; the frontend still shows only the health status.
- Live provider behaviour in CI: live calls are made by hand with `scripts/record_extractions.py` and `scripts/evaluate_evidence.py --live`.
- Anything about decisions, confidence, audit chain, feedback or attribution; those phases do not exist yet.
- Test counts change with every PR; this file records the Issue #86 run only.
