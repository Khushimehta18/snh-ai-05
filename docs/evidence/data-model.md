# Evidence Data Model

Added in Issue #77 (migration `backend/app/db/migrations/0002_evidence.sql`, types in `backend/app/evidence/models.py`). Design follows `docs/research/evidence-provenance.md`: relational tables with PROV-inspired names and an edge table. This is a design, not a measurement.

## Tables
| Table | Holds | Notes |
|---|---|---|
| `application` | stated income, requested amount, optional external reference | the unit a decision is about |
| `source` | name, type, reliability (0 to 1), `reliability_basis` | reliability values are a proposal (judgment), the basis text says why. Append-only: a changed value is a new row |
| `evidence` | one document of an application: type, JSON content, free text, SHA-256 `content_hash`, `source_timestamp`, `retrieved_at`, `injection_flag` | append-only; the same content cannot be stored twice in one application |
| `evidence_status_event` | status `raw`, `verified` or `rejected`, reason, actor, time | append-only. Current status is the latest event, so history is kept |
| `interpretation` | fields a model extracted, provider, model, prompt version, `fell_back` | model output kept apart from evidence; never counts as verified evidence |
| `edge` | relation `supports`, `contradicts`, `duplicates` or `derived_from` between two evidence rows, creator, time | append-only; no self edge; both ends must belong to the edge's application (checked by a trigger) |

## Rules enforced by the database
Valid JSON content, 64-character hash, known status and relation values, reliability in range with a non-empty basis, foreign keys on, no UPDATE or DELETE on the append-only tables. The triggers in the migration have the same effect as `make_append_only`; a test checks the helper still behaves the same. As noted in `docs/feasibility/spike-results.md`, someone with file access can drop triggers, so this is not tamper evidence; the hash chain (Phase 7) is.

## Mapping to W3C PROV
| This model | PROV term |
|---|---|
| `evidence` | Entity |
| `source` | Agent (what the evidence came from) |
| ingestion, verification and extraction (`evidence_status_event.actor`, `interpretation.provider`) | Activity and Agent |
| `edge` `derived_from` | wasDerivedFrom |
| `retrieved_at`, `source_timestamp` | generatedAtTime, with `retrieved_at` as the time this system received it |
| `supports`, `contradicts`, `duplicates` | no PROV equivalent; project relations |

The mapping is documented so a PROV export stays possible later; no export exists.

## Not in this Issue
Writing and reading rows (Issue #78), ingestion API (#80), verification rules (#82). Conflict, staleness and missing-field detection belong to Phase 6.
