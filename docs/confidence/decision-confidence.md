# Decision Confidence and the Calibrator

Added in Issue #124 (`backend/app/confidence/calibrator.py`, `config.py`, `calibrator_v1.json`, `repository.py`). Requirements FR9 and FR10; research basis `docs/research/confidence-calibration.md`. Results quoted are from unit tests (measured).

## What decision confidence means
The probability that a decision is judged correct once its outcome is known. It is a different quantity from the evidence confidence (how good the evidence is, `evidence-confidence.md`), from the model's own confidence (never used), and from calibration quality (Brier, ECE; Issue #126). What counts as correct for a REFER decision is defined with outcomes in Phase 8; this module only counts.

## Calculation
- Bucket: the decision label plus the evidence confidence band (`low` below 0.5, `mid` below 0.8, otherwise `high`), for example `APPROVE:high`.
- Prior: a Beta(a0, b0) whose mean is the evidence confidence, kept inside [0.05, 0.95], with a0 + b0 equal to the prior strength (4).
- Posterior mean: `(a0 + correct) / (a0 + b0 + total)`, using the latest stored counts of the bucket.
- With no outcomes in the bucket the value is the prior, and the result is flagged uncalibrated (`bucket_total` 0).

The record stored with a decision (`to_record`) holds both confidences, the four components, the bucket, the formula and calibrator versions, the prior and the counts used, so the value can be recomputed. An outcome update is a new `calibration_state` row (`update_counts` is pure, `append_state` stores it); reading real outcomes is Phase 8.

## Why this method
Log-probabilities are not available from the provider (spike 6), so temperature scaling is out. A Beta-Bernoulli update is exact for independent outcomes, stable with few of them, and every number in it can be shown. Spike 4 found that the update improves calibration but cannot create resolution: on simulated data it was no better than a base-rate forecast. The same limit applies here.

## Measured by unit tests
- The posterior reproduces the spike 4 values with a Beta(1,1) prior: 5 of 5 gives 0.857 (6/7) and 44 of 50 gives 0.865 (45/52).
- With no outcomes an evidence confidence of 0.9 gives a decision confidence of 0.9. After 2 correct of 10 it falls to 5.6/14 = 0.4; after 10 of 10 it rises. With 100 wrong outcomes a prior of 0.3 falls below 0.02, so many outcomes outweigh the prior.
- Values stay inside [0, 1] for evidence confidences from 0 to 1 and a range of counts. A state for a different bucket is refused.

## Proposals
`calibrator_v1.json` is marked `proposal pending contributor review`: the prior strength (4), the prior floor (0.05) and the band edges (0.5 and 0.8) are judgment, not measured.

## Limits
- The prior mean comes from the evidence confidence of this decision while the counts belong to the bucket, so two decisions in one bucket can have different priors. That is deliberate (the evidence of this case matters) but means the value is not a pure bucket rate.
- No real outcomes exist before Phase 8, so every stored confidence is uncalibrated for now; evaluation uses simulated outcomes only (Issue #128).
- Buckets with few outcomes are noisy; metrics report counts and a noisy flag (Issue #126).
