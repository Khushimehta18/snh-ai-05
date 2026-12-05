# Evidence Confidence

Added in Issue #123 (`backend/app/confidence/evidence.py`, `config.py`, `confidence_v1.json`). Requirement FR9: evidence confidence is computed from stored components, and a model's own confidence is never the answer. This is one of the four quantities kept apart in `docs/research/confidence-calibration.md` (model confidence, evidence confidence, decision confidence, calibration quality).

## Components
Each is in [0, 1] and returned separately with the formula version (`evidence-conf-v1`):

| Component | Meaning | Calculation |
|---|---|---|
| reliability | how reliable the sources of the used evidence are | mean source reliability of the verified evidence (the proposal table in `backend/app/evidence/reliability.py`) |
| coverage | how much of the required evidence exists | verified required documents divided by required documents |
| freshness | how recent the used evidence is | mean of `max(0, 1 - age / limit)` over verified evidence, age counted to the as-of date, limit from the policy config (90 days in rules-v2); a future date earns no extra freshness |
| consistency | what the findings say | product of one penalty per finding: 0.5 for a high severity finding, 0.9 for a low one; stale findings are skipped because freshness already counts age |

The value is the product of the four, so a weakness in one cannot be traded against strength in another. It is a transparent score, not a probability: it has not been calibrated against outcomes. Turning it into a probability that a decision is correct is the job of the calibrator (Issue #124).

## What it reads
Verified evidence metadata (source reliability, document date), the required document list, the as-of date and the stored findings. It does not read free text, model interpretations or any model-reported confidence; a test shows text claiming that documents agree changes nothing, and another that the module has no model imports.

## Proposals
The penalties are proposals by the project (judgment, not measured), in `confidence_v1.json` marked `proposal pending contributor review`. A high finding must not be penalised less than a low one (checked at load). The freshness limit and the source reliabilities are also proposals (`docs/confidence/rules-v2.md`, `docs/evidence/`).

## Measured on the core scenarios (as-of 2026-12-05, unit tests and a one-off run)
| Scenario | Value | Reliability | Coverage | Freshness | Consistency |
|---|---|---|---|---|---|
| S1 clean | 0.556 | 0.833 | 1.000 | 0.667 | 1.00 |
| S2 income conflict | 0.139 | 0.833 | 1.000 | 0.667 | 0.25 |
| S3 no bank statement | 0.296 | 0.800 | 0.667 | 0.556 | 1.00 |
| S4 injected text | 0.556 | 0.833 | 1.000 | 0.667 | 1.00 |
| S5 consistent overstatement | 0.556 | 0.833 | 1.000 | 0.667 | 1.00 |

S4 equals S1 because text is not read. S5 equals S1 because nothing in the evidence disagrees: this confidence cannot tell an overstated income from a true one, and says so by giving it the same value.

## Limits
- A clean S1 only reaches 0.556 because the identity document is 65 days old against a 90 day limit and freshness is linear; the absolute level depends on proposals and should not be read as a probability.
- Removing a document lowers coverage but could raise the mean reliability; the product keeps the net effect downward in the scenarios tested (S1 against S3), which is checked there, not proved for every configuration.
- Nothing here is checked against real outcomes (none exist before Phase 8).
