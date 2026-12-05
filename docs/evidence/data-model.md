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

## Diagram
```mermaid
erDiagram
    application ||--o{ evidence : has
    source ||--o{ evidence : "supplied by"
    evidence ||--|{ evidence_status_event : "history of"
    evidence ||--o{ interpretation : "read by a model"
    application ||--o{ edge : contains
    evidence ||--o{ edge : "from"
    evidence ||--o{ edge : "to"
    evidence {
        int id
        text doc_type
        json content
        text free_text
        text content_hash
        text source_timestamp
        text retrieved_at
        bool injection_flag
    }
    evidence_status_event {
        text status "raw, verified or rejected"
        text reason
        text actor
    }
    interpretation {
        json fields
        text provider
        text model
        text prompt_version
        bool fell_back
    }
    edge {
        text relation "supports, contradicts, duplicates, derived_from"
        text created_by
    }
    source {
        real reliability
        text reliability_basis
    }
```
The diagram shows the tables in migration `0002`; it was written from that file.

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

## Repository (Issue #78)
`backend/app/evidence/repository.py` is the only place with evidence SQL. Every write is one transaction and a failure leaves no partial rows.
- **Content hash.** SHA-256 of the canonical JSON of the content plus the free text with whitespace collapsed (sorted keys, no layout whitespace). Source and timestamps are not part of the hash.
- **Duplicates.** Content already stored for an application is not stored again: `add_evidence` returns the existing id and `created=False`. The Issue text said exact duplicates would be linked; with one row there is nothing to link, and the unique rule from #77 forbids a second row, so the returned id is the link. `duplicates` edges stay available for the near-duplicate cases Phase 6 detects (different content, same document).
- **Status.** A new item gets a `raw` event ("ingested", actor `system:ingest`) in the same transaction. `record_status` appends events; the current status is the latest one and `status_history` returns all of them.
- **Reading.** `get_evidence` and `list_evidence` return typed records with the current status; interpretations and edges have their own list functions.

## Ingestion (Issue #80)
`POST /applications` calls `ingest_application`, which stores the application, its sources and its documents in one transaction. A source row is reused when name, type, reliability and basis are identical and a new row is created when any differ (sources are append-only). Reliability comes from `backend/app/evidence/reliability.py`: payslip 0.7, bank statement 0.9, identity document 0.9, other 0.5. These are a proposal by the project, a judgment and not a measurement; the basis text is stored with each source row.

## Verification (Issue #82)
`backend/app/evidence/verify.py` moves evidence from `raw` to `verified` or `rejected` by deterministic rules, and appends a status event with the reason and actor `system:verify-v1`. Rules: supported document type (payslip, bank statement, identity document); payslips and bank statements need a positive numeric `income`; the source time is a valid ISO 8601 date, not after the receipt time and not before 2000-01-01 (a judgment); the stored hash matches the content. All failures are listed in the reason. Free text is never read, so text cannot influence the result, and documents are never compared with each other: conflicts, stale documents and missing documents are valid evidence and are Phase 6 findings. A second run changes nothing. `POST /applications/{id}/verify` runs it for an application. Evidence reads now include the source name, reliability and the basis for it.

## Graph API (Issue #84)
- `POST /applications/{id}/edges` stores an edge (`from_evidence_id`, `to_evidence_id`, `relation`, `created_by`). Rejected with 422 `validation_error` for a self edge, an unknown relation or extra fields; 422 `invalid_edge` when either evidence item does not exist or belongs to another application; 409 `edge_exists` for the same triple; 404 for an unknown application. The database repeats these rules (check constraint, unique key, application trigger) as a backstop.
- `GET /applications/{id}/graph` returns the application, every evidence item with its current status, source reliability and basis, stored interpretations, and all edges.
- Nothing in Phase 4 creates `supports`, `contradicts` or `derived_from` edges by itself. Later phases decide which edges exist (Phase 6 detects conflicts); this API only stores and serves them, so the edge written in the demo is a hand-made example, not a detection.

## Not in this Issue
Detection of any kind (Phase 6) and any decision logic. Conflict, staleness and missing-field detection belong to Phase 6.
