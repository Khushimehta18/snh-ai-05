# Stale and Duplicate Evidence Detection

Added in Issue #121 (`backend/app/findings/detect.py`: `stale_documents`, `duplicate_documents`, `detect_all`). Requirement FR7. Results quoted are from unit tests on synthetic data (measured).

## Stale
A verified document is stale when its date (the source timestamp) is more than `max_age_days` before the as-of date. Exactly the limit is still fresh. The result depends on the as-of date, so the same stored evidence is stale later and fresh earlier, and the as-of date is an argument that replays. A document dated after the as-of date is a temporal conflict (Issue #120), not a stale one.

The limit (90 days) is a proposal by the project (judgment, not measured), taken from the Phase 2 spike, and arrives in `rules-v2` config in Issue #122, pending the contributor's review. Severity is low per document because whether a stale document makes the evidence unusable is a decision rule, not a property of the finding.

## Duplicate
Two verified documents of the same type with identical, non-empty structured content under different evidence ids. Exact copies (same content and same text) are already stored once at ingestion, so this finds the same facts in differently worded documents. Empty content is ignored, since two identity documents with no structured fields have nothing to compare. A duplicate gives a low-severity finding and a `duplicates` edge, and has no effect on the decision; a repeat adds no support, which the evidence confidence in Issue #123 may reflect.

## Storing
The same repository function as conflicts: findings and edges in one transaction, skipping what is already stored (`INSERT OR IGNORE` on the unique keys).

## Measured on the synthetic set (300 generated applications, two seeds)
A one-off run of the detectors on the generator with the as-of date 2026-12-05 gave:
- Seed 20261205: 876 verified documents, 120 planted stale documents in 108 applications, 120 stale findings. Seed 7: 873 documents, 153 planted, 153 found in 137 applications. The test asserts that the stale document types equal the planted `stale` labels for every application of seed 20261205. The generator makes planted documents 100 to 200 days old and the rest 5 to 60, so none sits near the 90 day boundary; boundary behaviour is covered by unit tests.
- The generator plants no duplicates, so duplicate detection is covered by unit tests and a constructed application only, and no detection rate is claimed.

## Limits
- The age limit is one number for every document type; a bank statement and an identity document age differently in reality.
- Duplicate detection compares structured content only; paraphrased facts in free text are not seen.
- Nothing here changes a decision until Issue #122.
