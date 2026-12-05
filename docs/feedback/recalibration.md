# Recalibration From Outcomes

Added in Issue #168 (`backend/app/feedback/recalibrate.py`). FR10 and scenario S5. Boundaries: only the per-bucket counts of the confidence calibrator change; no rule threshold, no config file and no model changes by itself (project rule); nothing here reads outcome text; all outcomes are synthetic.

## Rule
Each decision contributes at most one observation to its bucket (decision label and evidence confidence band, stored with its confidence record): the correctness of its newest outcome.
- First outcome: one more observation, `(correct + right, total + 1)`.
- A correction that changes the verdict moves one count between right and wrong; the total does not change.
- A repeat of the same verdict changes nothing and writes no state row and no recalibration event.
- A decision without a confidence record (made before Phase 6) has no bucket and is not recalibrated.

Every change stores a new append-only `calibration_state` row with a new calibrator version: the configured version plus the number of updates so far, for example `beta-bernoulli-v1+r1`. The next decision in that bucket reads the new counts and its confidence record stores them (`bucket_correct`, `bucket_total`). The outcome row, the state row, the `outcome` event and the `recalibration` event are written in one transaction; a failure leaves none of them (tested).

## Not here
- A held-out split for reporting quality: fitting counts must not be reused to report calibration. That is applied in the feedback metrics (#172).
- A prior that moves in the face of outcomes: the Beta prior still comes from the evidence confidence; earlier work (spike 4, Phase 6) found the update fixes calibration but creates no resolution, and nothing here claims otherwise.

## Limits
Bucket counts from synthetic outcomes test the machinery, not real calibration. Concurrent writers are not tested.
