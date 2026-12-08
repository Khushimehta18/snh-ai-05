# Decision API

Added in Issue #103 (`backend/app/api/decisions.py`, `backend/app/decision/repository.py`). Errors use the common shape `{"error": {"code", "message", "details"}}`.

Order of use: `POST /applications` (submit), `POST /applications/{id}/verify`, then `POST /applications/{id}/decision`. Evidence that is still raw counts as missing, so deciding before verifying gives REFER.

| Method and path | Does |
|---|---|
| `POST /applications/{id}/decision` | Assembles the input, runs the pipeline and stores the decision and every rule result in one transaction. Optional body `{"as_of": "2026-12-05"}`; the default is today (UTC). Returns 201 with the stored decision. |
| `GET /applications/{id}/decision` | The latest decision. 404 `not_found` if none. |
| `GET /applications/{id}/decisions` | All decisions, oldest first, each with its confidence record. |

A decision holds the label, `reason_code`, `reason`, `rules_version`, `as_of`, the `snapshot` (evidence used, excluded and missing) and `rule_results`. Running it again adds a new decision; earlier ones stay (decisions are append-only), and the latest is the current one. An unknown application is 404; a bad date or an unknown body field is 422.

The policy file is loaded once when the app starts (`POLICY_CONFIG_PATH`, default the packaged `rules_v1.json`); an invalid file stops startup instead of running with wrong rules.

## Run for real
On a temporary database with uvicorn, the core scenarios gave (measured, synthetic data): S1 APPROVE `all_rules_passed`; S3 (no bank statement) REFER `missing_evidence`; S1 with a 50000 request REJECT `hard_rule_failed`.

## Limits
No authentication yet, and no explanation text (Issue #104). The decision does not check the stated income against evidence (Phase 6).
