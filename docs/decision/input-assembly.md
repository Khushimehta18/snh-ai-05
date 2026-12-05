# Decision Input Assembly

Added in Issue #101 (`backend/app/decision/inputs.py`). The milestone scope names retrieval, validation and missing-information detection; FR3 makes REFER mandatory when required evidence is missing.

## What `assemble` does
`assemble(db, application_id, config, as_of)` reads the application and its evidence through the repository and returns a `DecisionInput`:
- **used**: verified evidence only, with document type, content hash and structured content.
- **excluded**: raw and rejected evidence with its status. Nothing is dropped silently.
- **missing_documents**: the required documents (from the policy config checklist, `rules_v1.json`) that have no verified item, in checklist order. Raw evidence counts as missing, so submit, then verify, then decide.
- the stated income, requested amount and the as-of date.

## What it never reads
Free text and model interpretations. The input type has no field for them, and a test checks that a document carrying the S4 injection sentence leaves no trace of the text in the input or its snapshot.

## Snapshot
`DecisionInput.snapshot()` is the JSON stored with a decision: as-of date, stated income and amount, the evidence used and excluded (id, type, hash, status) and the missing list. Spike 5 showed replay needs these. Evidence is append-only, so the ids and hashes identify the exact rows.

## Checked
On the first 125 synthetic applications (core scenarios plus 120 generated, ingested and verified), the missing list equalled the planted `missing` label for every application, with nothing excluded (measured, synthetic data). That is expected: the checklist is the same list the generator drops from, so this tests the wiring, not detection skill.

## Not in this Issue
Rules (#100, done), the pipeline (#102), the API (#103). Conflicts, stale and duplicate documents are Phase 6.
