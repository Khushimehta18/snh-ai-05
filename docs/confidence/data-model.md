# Findings and Confidence Data Model

Added in Issue #119 (migration `backend/app/db/migrations/0005_findings_confidence.sql`, types in `backend/app/findings/models.py` and `backend/app/confidence/models.py`). Requirements FR5, FR7, FR9 and FR10. This is a design, not a measurement.

## Tables
| Table | Holds |
|---|---|
| `finding` | one thing a deterministic check noticed: application, kind (`income_mismatch`, `employer_mismatch`, `temporal`, `stale`, `duplicate`), severity (`high` or `low`), the evidence ids involved, details, detector version, as-of date |
| `confidence_record` | the confidence of one decision: evidence confidence, decision confidence, the components, bucket, formula and calibrator versions, the prior and the bucket counts used |
| `calibration_state` | correct and total outcome counts per bucket; an update is a new row and the latest row of a bucket is current |

All three are append-only (triggers refuse UPDATE and DELETE).

## Rules the schema enforces
- A finding is unique per application, kind, evidence set, detector version and as-of date. The key `evidence_key` is the sorted ids joined by commas, so detecting the same thing again changes nothing. A different as-of date or detector version is a new finding (staleness depends on the date).
- A finding names at least one evidence item.
- A decision has at most one confidence record.
- Confidence values are in [0, 1], the prior parameters are positive, and correct counts never exceed totals.

## Confidence kept as separate quantities
`docs/research/confidence-calibration.md` separates model confidence, evidence confidence, decision confidence and calibration quality. The schema stores evidence confidence, decision confidence and the four components (reliability, coverage, freshness, consistency) in separate fields, and never a model's own confidence. A record with no outcomes in its bucket (`bucket_total` 0) is uncalibrated: its value is the prior.

## Not in this Issue
The detectors (#120, #121), `rules-v2` (#122), the confidence formulas (#123, #124), the API (#125) and the metrics (#126). No real outcomes exist before Phase 8; counts here will come from simulated outcomes in evaluation only.
