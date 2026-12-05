# Conflict Detection

Added in Issue #120 (`backend/app/findings/detect.py`, `backend/app/findings/repository.py`). Requirement FR7 (inconsistent values detected deterministically) and FR5 (edges). Results quoted are from unit tests on synthetic data (measured).

## What is checked
Pure functions of verified evidence, the stated income, the as-of date and a tolerance. They read structured `content` and timestamps only, never free text or model interpretations (a test shows text claiming "all documents agree" changes nothing).

| Check | Finding | Severity | Rule |
|---|---|---|---|
| Income | `income_mismatch` | high | the stated income against each income document, and the payslip against the bank statement, when the relative difference exceeds the tolerance |
| Employer | `employer_mismatch` | low | payslip and bank statement name different employers (compared case-insensitively, ignoring outer spaces) |
| Temporal | `temporal` | high | a document dated after the as-of date, or a `period` later than the month the document is dated |

Relative difference is `abs(a - b)` divided by the larger of the two, so it does not depend on which figure is the reference. A difference exactly at the tolerance is not a conflict. A period earlier than the document month is normal (a payslip for November issued in December), and an unreadable period is ignored.

The tolerance is an argument. Its value (10 percent) comes from the `rules-v2` configuration added in Issue #122, and is a proposal by the project (judgment, not measured) pending the contributor's review.

## Storing
`add_findings` stores findings and implied edges in one transaction and skips what is already stored: a finding is unique for its evidence set, detector version and as-of date, and an edge for its pair and relation. A finding that joins two documents (income between documents, employer) becomes a `contradicts` edge created by `system:detect-v1`; a finding about one document has no edge. A different as-of date is a new finding.

## Measured on the synthetic set (300 generated applications plus the five fixed scenarios, two seeds)
- S2 gives two high income findings (stated against bank, payslip against bank) and one edge; S1, S3, S4 and S5 give none.
- Seed 20261205: 65 applications have a planted income conflict and 65 have an income finding; seed 7: 64 and 64. Equality is expected: the generator plants a bank figure 20 to 50 percent below the stated income, so every planted case is beyond the tolerance. This shows the wiring, not skill on subtler conflicts.
- Employer findings: 31 and 30 applications. The generator lists this planted case under `unseen` (a problem the Phase 2 checks did not look for); this detector does look for it. It is found only when both income documents are present.

## Limits
- S5 (income overstated consistently in the application and in every document) cannot be seen by any comparison here.
- Duplicate and stale detection come in Issue #121; the decision does not use findings until Issue #122.
- Comparisons need two sources. With one income document missing there is nothing to compare, and the missing document already forces REFER.
